"""Markdown Fast Preview - CudaText plugin.

Shows Markdown preview in an additional dlg_proc window using 'md_view' control.
Does not call browser - uses native md_view markdown viewer.
"""

from __future__ import annotations

import os
import platform
import json
import shutil
import unicodedata
from pathlib import Path
from typing import Any, Dict, Optional

from cudatext import *  # noqa: F401,F403

# CudaText does not export a '_' translation function in this version.
# Define a local stub: returns text unchanged (identity). CudaText may
# replace this at runtime if it provides its own _() translation.
def _(text: str) -> str:
    return text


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


def _save_json(path: Path, data: Dict[str, Any]) -> None:
    """Save JSON file with indent and trailing newline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file_handle:
        json.dump(data, file_handle, indent=4)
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


def _is_word_char(ch: str) -> bool:
    """Return True if ``ch`` should be part of a "word" (Unicode-aware).

    Includes letters from all scripts (Latin, CJK ideographs, Arabic,
    Hebrew, Devanagari, etc.), numbers and combining marks. Excludes
    punctuation, whitespace/separators and control characters so that
    word extraction stops at punctuation but keeps CJK/RTL glyphs.
    """
    cat = unicodedata.category(ch)
    return cat[0] in ('L', 'N', 'M')


def _load_markdown_editor(ed_self: Any, h_dlg: int) -> None:
    """Load the current editor buffer directly into md_view - no temp files."""
    h_md = dlg_proc(h_dlg, DLG_CTL_HANDLE, name='markdown1')
    if not h_md:
        return
    fn = ed_self.get_prop(PROP_FN, '')
    md_proc(h_md, MD_SET_FOLDER, os.path.dirname(fn) if fn else '')

    settings = _get_settings()
    fenced_hl_max_lines = settings.get('fenced_hl_max_lines', 500)
    try:
        line_count = ed_self.get_line_count()
    except Exception:  # pylint: disable=broad-except
        line_count = 0
    if line_count > fenced_hl_max_lines:
        md_proc(h_md, MD_SET_FENCED_HL, False)
    else:
        md_proc(h_md, MD_SET_FENCED_HL, True)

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


def _get_preview_dialog() -> int:
    """Return cached preview dialog handle, creating it on first use."""
    global _H_DLG
    if _H_DLG is None:
        _H_DLG = _create_preview_dialog()
    return _H_DLG


def _set_preview_cap(h_dlg: int, ed_self: Any) -> None:
    """Update the preview dialog cap to match the editor tab title."""
    if not h_dlg:
        return
    cap = 'Markdown Fast Preview'
    try:
        tab_title = ed_self.get_prop(PROP_TAB_TITLE, '')
        if tab_title:
            cap = tab_title
    except Exception:  # pylint: disable=broad-except
        pass
    dlg_proc(h_dlg, DLG_PROP_SET, prop={'cap': cap})


def run_preview(ed_self=None) -> None:
    """Preview the current editor buffer in the md_view dlg_proc window.

    Uses MD_LOAD_EDITOR directly - no get_text_all(), no temp files.
    Scroll position is saved before and restored after the reload.
    """
    if ed_self is None:
        ed_self = ed  # ed is the global editor object in CudaText

    if not ed_self:
        msg_box(_("No editor found"), MB_OK + MB_ICONERROR)
        return

    h_dlg = _get_preview_dialog()
    if not h_dlg:
        return

    h_md = dlg_proc(h_dlg, DLG_CTL_HANDLE, name='markdown1')
    scroll_y = 0
    if h_md:
        try:
            scroll_y = md_proc(h_md, MD_GET_SCROLL_Y) or 0
        except Exception:  # pylint: disable=broad-except
            scroll_y = 0

    # Refresh the preview from the live editor buffer
    _load_markdown_editor(ed_self, h_dlg)
    _set_preview_cap(h_dlg, ed_self)

    # Restore scroll position after reload
    if h_md and scroll_y:
        try:
            md_proc(h_md, MD_SET_SCROLL_Y, scroll_y)
        except Exception:  # pylint: disable=broad-except
            pass

    # Show as non-modal - returns immediately, doesn't take focus
    # User can place this window on 2nd monitor or split between monitors
    dlg_proc(h_dlg, DLG_SHOW_NONMODAL)


def run_preview_text(text: str, ed_self=None) -> None:
    """Preview markdown text (e.g. selection) in md_view (no temp files).

    Sets the given ``text`` directly into md_view via MD_SET_TEXT, so only
    the passed text is rendered — not the whole editor buffer.
    """
    if not text or not text.strip():
        return
    if ed_self is None:
        ed_self = ed
    h_dlg = _get_preview_dialog()
    if not h_dlg:
        return

    h_md = dlg_proc(h_dlg, DLG_CTL_HANDLE, name='markdown1')
    scroll_y = 0
    if h_md:
        try:
            scroll_y = md_proc(h_md, MD_GET_SCROLL_Y) or 0
        except Exception:  # pylint: disable=broad-except
            scroll_y = 0
        fn = ed_self.get_prop(PROP_FN, '') if ed_self else ''
        md_proc(h_md, MD_SET_FOLDER, os.path.dirname(fn) if fn else '')
        # Fenced-block highlight: default ON for text preview
        md_proc(h_md, MD_SET_FENCED_HL, True)
        md_proc(h_md, MD_SET_TEXT, text)

    _set_preview_cap(h_dlg, ed_self)

    # Restore scroll position after reload
    if h_md and scroll_y:
        try:
            md_proc(h_md, MD_SET_SCROLL_Y, scroll_y)
        except Exception:  # pylint: disable=broad-except
            pass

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

    def toggle_live_preview(self) -> None:
        """Toggle live preview on-the-fly.

        Flips the 'live_preview' setting and persists it to the settings file.
        When on, preview updates automatically on editor text-change pause.
        When turned on, immediately force-renders the current editor content.
        """
        settings = _get_settings()
        current = bool(settings.get('live_preview', False))
        new_value = not current
        settings['live_preview'] = new_value
        _save_json(SETTINGS_FILE, settings)
        state = "ON" if new_value else "OFF"
        msg_box(_("Live Preview: {}").format(state), MB_OK + MB_ICONINFO)
        if new_value:
            # Immediately force-render the current document
            run_preview(ed)

    def config(self) -> None:
        """Open plugin settings dialog."""
        # Ensure default settings exist before opening the file
        _copy_default_settings()
        # Open the settings file in a CudaText tab
        file_open(str(SETTINGS_FILE))

    def on_change_slow(self, ed_self: Any = None) -> None:
        """Called on editor text change pause.

        Live-preview is rendered only when setting 'live_preview' is true
        (off by default, to avoid auto-preview at startup).
        """
        if not _get_settings().get('live_preview', False):
            return
        if ed_self is None:
            ed_self = ed
        if ed_self:
            run_preview(ed_self)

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


    def run_sel(self) -> None:
        """Preview selected text/word from editor in md_view.

        Selection flow:
          1. If a text selection exists, render it verbatim — this includes
             all Unicode characters (Latin, CJK ideographs, Arabic, Hebrew,
             emoji, symbols, etc.) exactly as selected.
          2. Otherwise extract the word under the caret using Unicode-aware
             boundaries: letters from all scripts (incl. CJK, Arabic,
             Hebrew, Devanagari...), numbers and combining marks are part of
             the word; punctuation and whitespace act as boundaries.

        Rendering notes:
          - md_view renders native markdown only. No extensions are
            supported: tables, footnotes, task lists, mermaid diagrams,
            codehilite, TOC, abbreviations, math, etc. appear as raw
            markdown source.
          - Non-ASCII characters (UTF-8) are rendered as-is by md_view;
            double-width Asian glyphs may have imperfect advance width.
          - Inline schemes (URLs) render as clickable links; markdown
            image syntax ``![alt](url)`` renders as an image placeholder
            or raw text depending on md_view capabilities.
        """
        ed_sel = ed.get_text_sel()
        if not ed_sel.strip():
            # Get word under cursor
            carets = ed.get_carets()
            if not carets:
                # Use translation function or string directly
                msg_box(_("No selection found"), MB_OK + MB_ICONINFO)
                return
            inf = carets[0]
            x0, y0 = inf[0], inf[1]  # pylint: disable=C0103
            text = ed.get_text_line(y0)
            if x0 < len(text):
                # Unicode-aware word extraction: includes letters from all
                # scripts (Latin, CJK ideographs, Arabic, Hebrew, etc.),
                # numbers and combining marks. Punctuation and whitespace
                # act as word boundaries.
                x1 = x0
                while x1 > 0 and _is_word_char(text[x1 - 1]):
                    x1 -= 1
                x2 = x0
                while x2 < len(text) and _is_word_char(text[x2]):
                    x2 += 1
                ed_sel = text[x1:x2]
        if not ed_sel.strip():
            # Use translation function or string directly
            msg_box(_("No selection found"), MB_OK + MB_ICONINFO)
            return
        # Preview selection in-memory, without changing the editor or temp files
        run_preview_text(ed_sel, ed)
