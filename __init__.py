"""Markdown Fast Preview - CudaText plugin.

Shows Markdown preview in an additional dlg_proc window using 'md_view' control.
Does not call browser - uses native md_view markdown viewer.
"""

from __future__ import annotations

import os
import platform
import json
import shutil
from pathlib import Path
from typing import Any, Dict, Optional

from cudatext import *  # noqa: F401,F403


# app_path(APP_DIR_SETTINGS) resolves CudaText's profile "settings" dir on all OSes:
#   Windows (portable): <CudaText folder>/settings
#   Linux/BSD: <XDG_CONFIG_HOME or ~/.config>/cudatext/settings (portable: <CudaText folder>/settings)
#   macOS: ~/Library/Application Support/CudaText/settings (portable: <CudaText folder>/settings)
#   Haiku: /boot/home/config/settings/cudatext/settings
SETTINGS_DIR = Path(app_path(APP_DIR_SETTINGS))
PLUGIN_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = SETTINGS_DIR / "cuda_markdown_fast_preview.json"
DEFAULT_SETTINGS_FILE = PLUGIN_DIR / "settings" / "cuda_markdown_fast_preview_default_settings.json"


def _load_json(path: Path) -> Dict[str, Any]:
    """Load JSON file, return empty dict if not found."""
    if not path.is_file():
        return {}
    with path.open("r", encoding="utf-8-sig") as file_handle:
        return json.load(file_handle)


def _copy_default_settings() -> None:
    """Copy bundled default settings to profile dir when missing or empty."""
    data = _load_json(SETTINGS_FILE) if SETTINGS_FILE.is_file() else None
    if data:
        return
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DEFAULT_SETTINGS_FILE, SETTINGS_FILE)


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


def _load_markdown_editor(ed_self: Any, h_dlg: int) -> None:
    """Load the current editor buffer directly into md_view - no temp files."""
    h_md = dlg_proc(h_dlg, DLG_CTL_HANDLE, name='markdown1')
    if not h_md:
        return
    fn = ed_self.get_prop(PROP_FN, '')
    md_proc(h_md, MD_SET_FOLDER, os.path.dirname(fn) if fn else '')
    md_proc(h_md, MD_LOAD_EDITOR, ed_self.get_prop(PROP_HANDLE_SELF))


# Cached handle of the single preview dialog (created on first preview run).
_H_DLG: Optional[int] = None


def _get_font_name() -> str:
    """Get the font for the current OS (3 OS-specific font options)."""
    settings = _get_settings()
    system = platform.system()
    if system == 'Windows':
        return settings.get('md_view_font_windows', 'Consolas')
    if system == 'Darwin':
        return settings.get('md_view_font_macos', 'Menlo')
    return settings.get('md_view_font_linux', 'DejaVu Sans Mono')


def _create_preview_dialog() -> int:
    """Create the preview dialog once and return its handle."""
    h_dlg = dlg_proc(0, DLG_CREATE)
    if not h_dlg:
        return 0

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
            'font_name': _get_font_name(),
            'font_size': 10,
        })
        return h_dlg

    # Fallback: try 'editor' control if md_view not available
    n_ctl = dlg_proc(h_dlg, DLG_CTL_ADD, 'editor')
    if n_ctl >= 0:
        dlg_proc(h_dlg, DLG_CTL_PROP_SET, index=n_ctl, prop={
            'name': 'md_view',
            'align': ALIGN_CLIENT,
        })
        return h_dlg

    dlg_proc(h_dlg, DLG_FREE)
    msg_box(_("Cannot create preview window"), MB_OK + MB_ICONERROR)
    return 0


def _set_markdown_text(text: str, ed_self: Any, h_dlg: int) -> None:
    """Show in-memory markdown text in md_view (no temp files)."""
    h_md = dlg_proc(h_dlg, DLG_CTL_HANDLE, name='markdown1')
    if h_md:
        fn = ed_self.get_prop(PROP_FN, '')
        md_proc(h_md, MD_SET_FOLDER, os.path.dirname(fn) if fn else '')
        md_proc(h_md, MD_SET_TEXT, text)
    else:
        # Editor fallback control
        dlg_proc(h_dlg, DLG_CTL_PROP_SET, name='md_view', prop={'val': text})


def _get_preview_dialog() -> int:
    """Return cached preview dialog handle, creating it on first use."""
    global _H_DLG
    if _H_DLG is None:
        _H_DLG = _create_preview_dialog()
    return _H_DLG


def _get_preview_caption(ed_self: Any) -> str:
    """Get caption for the preview dialog.

    Shows the first heading (e.g. '# Title') of the file, or the first
    line for unnamed buffers, or the file name without extension.
    """
    if ed_self is None:
        return 'Markdown Fast Preview'
    try:
        fn = ed_self.get_prop(PROP_FN, '')
    except Exception:  # pylint: disable=broad-except
        fn = ''
    if not fn:
        # Unnamed buffer: use the first line
        try:
            line = ed_self.get_text_line(0)
        except Exception:  # pylint: disable=broad-except
            line = ''
        line = (line or '').strip()
        if not line:
            return 'Markdown Fast Preview'
        return line
    # File-based: look for the first heading
    try:
        with open(fn, 'r', encoding='utf-8', errors='replace') as file_handle:
            for line in file_handle:
                s = line.strip()
                if not s:
                    continue
                if s.startswith('#') and (len(s) < 2 or s[1] in ' \t'):
                    # Heading: strip leading '#'s
                    heading = s.lstrip('#').strip()
                    if heading:
                        return heading
                    break
                # First non-empty, non-heading line - stop scanning
                break
    except Exception:  # pylint: disable=broad-except
        pass
    # Fallback: file name without extension
    base = os.path.basename(fn)
    return os.path.splitext(base)[0] if base else 'Markdown Fast Preview'


def _set_preview_cap(h_dlg: int, ed_self: Any) -> None:
    """Update the preview dialog cap to reflect the current editor."""
    if not h_dlg:
        return
    dlg_proc(h_dlg, DLG_PROP_SET, prop={'cap': _get_preview_caption(ed_self)})


def run_preview(ed_self=None) -> None:
    """Preview the current editor buffer in the md_view dlg_proc window.

    Uses MD_LOAD_EDITOR directly - no get_text_all(), no temp files.
    """
    if ed_self is None:
        ed_self = ed  # ed is the global editor object in CudaText

    if not ed_self:
        msg_box(_("No editor found"), MB_OK + MB_ICONERROR)
        return

    h_dlg = _get_preview_dialog()
    if not h_dlg:
        return

    # Refresh the preview from the live editor buffer
    _load_markdown_editor(ed_self, h_dlg)
    _set_preview_cap(h_dlg, ed_self)

    # Show as non-modal - returns immediately, doesn't take focus
    # User can place this window on 2nd monitor or split between monitors
    dlg_proc(h_dlg, DLG_SHOW_NONMODAL)


def run_preview_text(text: str, ed_self=None) -> None:
    """Preview arbitrary markdown text (e.g. selection) without temp files."""
    if not text or not text.strip():
        return
    if ed_self is None:
        ed_self = ed
    h_dlg = _get_preview_dialog()
    if not h_dlg:
        return
    _set_markdown_text(text, ed_self, h_dlg)
    _set_preview_cap(h_dlg, ed_self)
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
        """Initialize plugin state and install default settings on first run."""
        _copy_default_settings()

    def run(self) -> None:
        """Preview markdown in the md_view dlg_proc window."""
        run_preview(ed)

    def config(self) -> None:
        """Open plugin settings dialog."""
        # Ensure default settings exist before opening the file
        _copy_default_settings()
        # Open the settings file in a CudaText tab
        file_open(str(SETTINGS_FILE))

    def on_change_slow(self, ed_self: Any = None) -> None:
        """Called on editor text change pause.

        Does NOT auto-preview - the preview is rendered on demand only.
        """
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
        self.run()

    def on_click_right(self, ed_self, state) -> None:  # pylint: disable=W0613
        """Called on right-click context menu.

        Shows markdown preview in the additional window from context menu.
        """
        # Context menu "Markdown Fast Preview -> Preview / Preview Selection" disabled
        # menu_proc('text', MENU_ADD, caption='-')
        # context_menu_id = menu_proc('text', MENU_ADD, caption='Markdown Fast Preview')
        # menu_proc(context_menu_id, MENU_ADD, command='cuda_markdown_fast_preview.run', caption='Preview')
        # menu_proc(context_menu_id, MENU_ADD, command='cuda_markdown_fast_preview.run_sel', caption='Preview Selection')
        # Show preview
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
            # Preview selection in-memory, without changing the editor or temp files
            run_preview_text(s_sel, ed_self)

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
        # Preview selection in-memory, without changing the editor or temp files
        run_preview_text(ed_sel, ed)
