"""Markdown Fast Preview - CudaText plugin.

Shows Markdown preview in an additional dlg_proc window using 'md_view' control.
Does not call browser - uses native md_view markdown viewer.
"""

from __future__ import annotations

import os
import sys
import json
from pathlib import Path
from typing import Any, Dict, Optional  # Tuple not needed directly

from cudatext import *  # noqa: F401,F403


# Use PLUGIN_DIR from __file__
# APP_DIR_SETTINGS is provided by from cudatext import * (value: 1)
# Use app_path() to resolve the CudaText user settings directory
# On Linux: /home/ashed/.config/cudatext/settings/
# On Windows: %APPDATA%\CudaText\settings\
SETTINGS_DIR = app_path(APP_DIR_SETTINGS)
# Verify it's a valid, writable directory
if not os.path.isdir(SETTINGS_DIR):
    SETTINGS_DIR = str(Path.home()) + "/.config/cudatext/settings"

PLUGIN_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = Path(SETTINGS_DIR) / "cuda_markdown_fast_preview.json"
DEFAULT_SETTINGS_FILE = PLUGIN_DIR / "settings_default.json"


# Ensure plugin dir is in sys.path for bundled packages
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))


def _load_json(path: Path) -> Dict[str, Any]:
    """Load JSON file, return empty dict if not found."""
    if not path.is_file():
        return {}
    try:
        with path.open("r", encoding="utf-8-sig") as file_handle:
            return json.load(file_handle)
    except Exception:
        return {}


def _save_json(path: Path, data: Dict[str, Any]) -> None:
    """Save JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file_handle:
        json.dump(data, file_handle, indent=2)
        file_handle.write("\n")


def _get_settings() -> Dict[str, Any]:
    """Load user settings, falling back to defaults."""
    defaults = _load_json(DEFAULT_SETTINGS_FILE)
    user = _load_json(SETTINGS_FILE)
    # Deep merge: user overrides defaults
    result: Dict[str, Any] = {}
    for key in defaults:
        if key in user:
            if isinstance(defaults[key], dict) and isinstance(user[key], dict):
                result[key] = _deep_merge(defaults[key], user[key])
            else:
                result[key] = user[key]
        else:
            result[key] = defaults[key]
    # Add user-only keys
    for key in user:
        if key not in result:
            result[key] = user[key]
    return result


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Deep merge two dicts, override wins."""
    result: Dict[str, Any] = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _load_markdown_file(file_path: str, h_dlg: int) -> None:
    """Load a markdown file into the md_view control.

    Uses the native md_proc API (same as cuda_testing_dlg_proc pattern).
    """
    h_md = dlg_proc(h_dlg, DLG_CTL_HANDLE, name='markdown1')
    if h_md:
        # Set folder and load file using native md_proc
        md_proc(h_md, MD_SET_FOLDER, os.path.dirname(file_path))
        md_proc(h_md, MD_LOAD_FILE, file_path)


def _get_markdown_extensions() -> Tuple[list, dict, bool, bool]:
    """Get markdown extensions configuration from settings.

    Returns tuple of (extensions list, extensions configs dict, enable_task_lists, enable_mermaid).
    These extensions can be used with Python-Markdown rendering.
    The md_view control natively supports CommonMark features including tables.
    """
    settings = _get_settings()
    extensions = settings.get("markdown_extensions", [])
    configs = settings.get("markdown_extensions_config", {})
    enable_task_lists = settings.get("enable_task_lists", True)
    enable_mermaid = settings.get("enable_mermaid", True)
    return extensions, configs, enable_task_lists, enable_mermaid


def run_preview(ed_self=None) -> None:
    """Preview markdown in the md_view dlg_proc window.

    Uses the native md_view control's built-in markdown viewer.
    Does not call browser - relies on md_view's built-in renderer.
    """
    if ed_self is None:
        ed_self = ed  # ed is the global editor object in CudaText

    if not ed_self:
        msg_box(_("No editor found"), MB_OK + MB_ICONERROR)
        return

    # Get current editor text
    try:
        text = ed_self.get_text_all()
    except Exception:  # pylint: disable=broad-except
        text = ""

    if not text.strip():
        msg_box(_("The editor is empty"), MB_OK + MB_ICONINFORMATION)
        return

    # Create dialog
    h_dlg = dlg_proc(0, DLG_CREATE)
    if not h_dlg:
        return

    # Set dialog properties - non-modal, doesn't take focus
    # topmost=False lets CudaText window stay on top
    dlg_proc(h_dlg, DLG_PROP_SET, prop={
        'cap': 'Markdown Fast Preview',
        'x': 100,
        'y': 100,
        'w': 800,
        'h': 600,
        'border': DBORDER_SIZE,
        'topmost': False,  # Don't take focus - let CudaText stay on top
        'vis': True,
        'autosize': False,
        'taskbar': 2,  # Never show on taskbar
    })

    # Add md_view control - this is the special markdown viewer control
    # md_view displays markdown natively without browser dependency
    n_ctl = dlg_proc(h_dlg, DLG_CTL_ADD, 'md_view')
    if n_ctl >= 0:
        # Configure the md_view control
        dlg_proc(h_dlg, DLG_CTL_PROP_SET, index=n_ctl, prop={
            'name': 'markdown1',  # Required name for DLG_CTL_HANDLE lookup
            'align': ALIGN_CLIENT,  # Stretch to fill the dialog
            'border': False,
            'font_name': 'Consolas',
            'font_size': 10,
        })

        # Load the markdown text into the md_view control
        # Use a temporary file approach since md_view loads from files
        tmp_dir = os.path.join(os.path.dirname(__file__), '.tmp_preview')
        os.makedirs(tmp_dir, exist_ok=True)

        # Use the editor's filename or create a temp named file
        fn = ed_self.get_prop(PROP_FN, '')
        if fn and os.path.isfile(fn):
            # Use the actual file
            _load_markdown_file(fn, h_dlg)
        else:
            # Write to temp file and load
            tmp_fn = os.path.join(tmp_dir, 'preview.md')
            with open(tmp_fn, 'w', encoding='utf-8') as file_handle:
                file_handle.write(text)
            _load_markdown_file(tmp_fn, h_dlg)
    else:
        # Fallback: try 'editor' control if md_view not available
        n_ctl = dlg_proc(h_dlg, DLG_CTL_ADD, 'editor')
        if n_ctl >= 0:
            dlg_proc(h_dlg, DLG_CTL_PROP_SET, index=n_ctl, prop={
                'name': 'md_view',
                'align': ALIGN_CLIENT,
                'val': text,
            })
        else:
            msg_box(_("Cannot create preview window"), MB_OK + MB_ICONERROR)
            return

    # Show as non-modal - returns immediately, doesn't take focus
    # User can place this window on 2nd monitor or split between monitors
    dlg_proc(h_dlg, DLG_SHOW_NONMODAL)


def _open(filename: str, *args, **kwargs):
    """Compatibility wrapper for open() across Python versions."""
    return open(filename, *args, **kwargs)


def _open_builtin(filename: str, *args, **kwargs):
    """Built-in open function."""
    return open(filename, *args, **kwargs)


class Command:
    """CudaText command and event handlers for Markdown Fast Preview."""

    menu_inited = False

    def __init__(self) -> None:
        """Initialize plugin state and ensure settings file exists."""
        DEFAULT_SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        # Always ensure settings file has latest defaults (merge if exists, create if not)
        default_data = _load_json(DEFAULT_SETTINGS_FILE)
        if not SETTINGS_FILE.is_file():
            # Create settings file with defaults if it doesn't exist
            _save_json(SETTINGS_FILE, default_data)
        else:
            # Merge/update: ensure all default keys are present, add missing ones
            user_data = _load_json(SETTINGS_FILE)
            result: Dict[str, Any] = {}
            for key in default_data:
                if key in user_data:
                    if isinstance(default_data[key], dict) and isinstance(user_data[key], dict):
                        result[key] = _deep_merge(default_data[key], user_data[key])
                    else:
                        result[key] = user_data[key]
                else:
                    result[key] = default_data[key]
            # Add user-only keys
            for key in user_data:
                if key not in result:
                    result[key] = user_data[key]
            _save_json(SETTINGS_FILE, result)

    def run(self) -> None:
        """Preview markdown in the md_view dlg_proc window."""
        run_preview(ed)

    def config(self) -> None:
        """Open plugin settings dialog."""
        # Open the settings file in a CudaText tab
        try:
            file_open(str(SETTINGS_FILE))
        except Exception:
            msg_box(_("Cannot open settings"), MB_OK + MB_ICONERROR)

    def on_change_slow(self, ed_self: Any) -> None:
        """Called on editor text change pause - no auto-reload for fast preview."""
        # Fast preview doesn't support auto-reload by design - user triggers manually
        pass  # pylint: disable=W0107

    def on_save(self, ed_self: Any) -> None:
        """Called on file save - no action needed."""
        pass  # pylint: disable=W0107

    def on_close(self, ed_self: Any) -> None:
        """Called on editor close - cleanup preview dialogs."""
        # No persistent state to clean up for this plugin
        pass  # pylint: disable=W0107

    def on_lexer(self, ed_self: Any) -> None:
        """Called on lexer change - re-preview if needed.

        Does NOT open preview window automatically - user triggers manually
        via \"Markdown Fast Preview\\Preview\" command or context menu.
        """
        # User-triggered only - no automatic preview on lexer change
        pass  # pylint: disable=W0107

    def on_menu(self, id_dlg: int, id_ctl: int, data: str = '', info: str = '') -> None:  # pylint: disable=W0613
        """Called on context menu event.

        Trigger the markdown preview when context menu action is performed.
        """
        try:
            self.run()
        except Exception as e:
            # Log error but don't crash the plugin
            import traceback
            traceback.print_exc()

    def on_click_right(self, ed_self, state) -> None:  # pylint: disable=W0613
        """Called on right-click context menu.

        Shows markdown preview in the additional window from context menu.
        """
        # Initialize context menu (remove menu_inited restriction - work every click)
        menu_proc('text', MENU_ADD, caption='-')
        context_menu_id = menu_proc('text', MENU_ADD, caption='Markdown Fast Preview')
        menu_proc(context_menu_id, MENU_ADD, command='cuda_markdown_fast_preview.run', caption='Preview')
        menu_proc(context_menu_id, MENU_ADD, command='cuda_markdown_fast_preview.run_sel', caption='Preview Selection')
        # Show preview
        try:
            # Get selected text or word under cursor
            s_sel = ed_self.get_text_sel()
            if not s_sel.strip():
                # Get word under cursor
                inf = ed_self.get_carets()[0]
                x0, y0 = inf[0], inf[1]
                text = ed_self.get_text_line(y0)
                if x0 < len(text):
                    # Simple word extraction - supports English, Cyrillic, French, Spanish, German
                    chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
                    chars += 'абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
                    chars += 'éèêëàâäèéêïîôùûüÿÑñÇçÀÉÈÊËÀÉÈÊË'
                    chars += 'áéíóúñüÁÉÍÓÚÑÜ'
                    chars += 'äöüßÄÖÜ'
                    x1 = x0
                    while x1 > 0 and text[x1 - 1] in chars:
                        x1 -= 1
                    x2 = x0
                    while x2 < len(text) and text[x2] in chars:
                        x2 += 1
                    s_sel = text[x1:x2]

            if s_sel and s_sel.strip():
                # Preview selection - save original, set selection, preview, restore
                original_text = ed_self.get_text_all()
                ed_self.set_text(s_sel)
                try:
                    run_preview(ed_self)
                finally:
                    ed_self.set_text(original_text)
        except Exception as e:
            # Log error during preview
            import traceback
            traceback.print_exc()

    def run_sel(self) -> None:
        """Preview selected text/word from editor."""
        ed_sel = ed.get_text_sel()
        if not ed_sel.strip():
            # Get word under cursor
            carets = ed.get_carets()
            if not carets:
                # Use translation function or string directly
                msg_box(_("No selection found"), MB_OK + MB_ICONINFORMATION)
                return
            inf = carets[0]
            x0, y0 = inf[0], inf[1]  # pylint: disable=C0103
            text = ed.get_text_line(y0)
            if x0 < len(text):
                # Simple word extraction - supports English, Cyrillic, French, Spanish, German
                chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
                chars += 'абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
                chars += 'éèêëàâäèéêïîôùûüÿÑñÇçÀÉÈÊËÀÉÈÊË'
                chars += 'áéíóúñüÁÉÍÓÚÑÜ'
                chars += 'äöüßÄÖÜ'
                x1 = x0
                while x1 > 0 and text[x1 - 1] in chars:
                    x1 -= 1
                x2 = x0
                while x2 < len(text) and text[x2] in chars:
                    x2 += 1
                ed_sel = text[x1:x2]
        if not ed_sel.strip():
            # Use translation function or string directly
            msg_box(_("No selection found"), MB_OK + MB_ICONINFORMATION)
            return
        # Temporarily set editor content to selection, preview, then restore
        original_text = ed.get_text_all()
        ed.set_text_all(ed_sel)
        try:
            run_preview(ed)
        finally:
            ed.set_text_all(original_text)  # pylint: disable=W0107
