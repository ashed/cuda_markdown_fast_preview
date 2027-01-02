"""Markdown Fast Preview - CudaText plugin.

Shows Markdown preview in an additional dlg_proc window using 'md_view' control.
Does not call browser - uses native md_view markdown viewer.
"""

from __future__ import annotations

import os
import platform
import json
import shutil
import re
import unicodedata
from pathlib import Path

from cudatext import *  # noqa: F401,F403

# CudaText does not export a '_' translation function in this version.
def _(text: str) -> str:
    return text


# Paths
SETTINGS_DIR = Path(app_path(APP_DIR_SETTINGS))
PLUGIN_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = SETTINGS_DIR / "cuda_markdown_fast_preview.json"
DEFAULT_SETTINGS_FILE = PLUGIN_DIR / "settings" / "cuda_markdown_fast_preview_default_settings.json"


# ---- Global option variables (loaded once from JSON in Command.__init__) ----
opt_dialog_caption = 'Markdown Fast Preview'
opt_dialog_x = 100
opt_dialog_y = 100
opt_dialog_width = 800
opt_dialog_height = 600
opt_dialog_taskbar = 2
opt_md_view_font_size = 10
opt_md_view_font_windows = 'Consolas'
opt_md_view_font_linux = 'DejaVu Sans Mono'
opt_md_view_font_macos = 'Menlo'
opt_fenced_hl_max_lines = 500
opt_live_preview = False


def _load_json(path: Path) -> dict:
    """Load JSON file, return empty dict if not found."""
    if not path.is_file():
        return {}
    with path.open("r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def _copy_default_settings() -> None:
    """Copy bundled default settings to profile dir when missing or empty."""
    data = _load_json(SETTINGS_FILE) if SETTINGS_FILE.is_file() else None
    if data:
        return
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DEFAULT_SETTINGS_FILE, SETTINGS_FILE)


def _save_json(path: Path, data: dict) -> None:
    """Save JSON file with indent and trailing newline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=4)
        fh.write("\n")


def _is_word_char(ch: str) -> bool:
    """Return True if ch should be part of a word (Unicode-aware)."""
    cat = unicodedata.category(ch)
    return cat[0] in ('L', 'N', 'M')


def _get_font_name() -> str:
    """Get the font for the current OS (3 OS-specific font options)."""
    system = platform.system()
    if system == 'Windows':
        return opt_md_view_font_windows
    if system == 'Darwin':
        return opt_md_view_font_macos
    return opt_md_view_font_linux


def _preprocess_markdown(text: str) -> str:
    """Convert SVG image references to links — native md_view doesn't support .svg.
    Handles ![alt](file.svg), ![alt](file.svg "title"), and <img src="file.svg">.
    """
    # ![alt](file.svg) or ![alt](file.svg "title")
    text = re.sub(r'!\[([^\]]*)\]\(([^)]*?\.svg[^)]*)\)', r'[\1](\2)', text, flags=re.IGNORECASE)
    # <img src="file.svg" ... /> or <img src='file.svg' ... />
    text = re.sub(r'<img[^>]+src=["\']([^"\']*?\.svg)[^"\']*["\'][^>]*>', r'<a href="\1">[SVG image]</a>', text, flags=re.IGNORECASE)
    return text


# Cached handle of the single preview dialog
_H_DLG = None


def _save_dialog_size_pos(h_dlg: int) -> None:
    """Save current dialog x/y/w/h to global option variables and persist to JSON."""
    global opt_dialog_x, opt_dialog_y, opt_dialog_width, opt_dialog_height
    prop = dlg_proc(h_dlg, DLG_PROP_GET)
    if isinstance(prop, dict):
        opt_dialog_x = prop.get('x', opt_dialog_x)
        opt_dialog_y = prop.get('y', opt_dialog_y)
        opt_dialog_width = prop.get('w', opt_dialog_width)
        opt_dialog_height = prop.get('h', opt_dialog_height)
        # Persist immediately so next startup restores correct size/pos
        data = _load_json(SETTINGS_FILE)
        data['dialog_x'] = opt_dialog_x
        data['dialog_y'] = opt_dialog_y
        data['dialog_width'] = opt_dialog_width
        data['dialog_height'] = opt_dialog_height
        _save_json(SETTINGS_FILE, data)


def _create_preview_dialog() -> int:
    """Create the preview dialog once and return its handle."""
    h_dlg = dlg_proc(0, DLG_CREATE)
    if not h_dlg:
        return 0

    dlg_proc(h_dlg, DLG_PROP_SET, prop={
        'cap': opt_dialog_caption,
        'x': opt_dialog_x,
        'y': opt_dialog_y,
        'w': opt_dialog_width,
        'h': opt_dialog_height,
        'border': DBORDER_SIZE,
        'taskbar': opt_dialog_taskbar,
    })

    n_ctl = dlg_proc(h_dlg, DLG_CTL_ADD, 'md_view')
    if n_ctl >= 0:
        dlg_proc(h_dlg, DLG_CTL_PROP_SET, index=n_ctl, prop={
            'name': 'markdown1',
            'align': ALIGN_CLIENT,
            'border': False,
            'font_name': _get_font_name(),
            'font_size': opt_md_view_font_size,
        })
        return h_dlg

    dlg_proc(h_dlg, DLG_FREE)
    msg_box(_("Cannot create preview window"), MB_OK + MB_ICONERROR)
    return 0


def _is_dlg_visible(h_dlg: int) -> bool:
    """Check if dialog is currently visible (avoid flicker on re-show)."""
    prop = dlg_proc(h_dlg, DLG_PROP_GET)
    return isinstance(prop, dict) and prop.get('vis', False)


def _get_preview_dialog() -> int:
    """Return cached preview dialog handle, creating it on first use."""
    global _H_DLG
    if _H_DLG is None:
        _H_DLG = _create_preview_dialog()
    return _H_DLG


def _set_preview_cap(h_dlg: int, ed_self) -> None:
    """Update the preview dialog cap to match the editor tab title."""
    if not h_dlg:
        return
    cap = opt_dialog_caption
    tab_title = ed_self.get_prop(PROP_TAB_TITLE, '')
    if tab_title:
        cap = tab_title
    dlg_proc(h_dlg, DLG_PROP_SET, prop={'cap': cap})


def run_preview(ed_self=None) -> None:
    """Preview the current editor buffer in the md_view dlg_proc window.

    Uses MD_LOAD_EDITOR directly - no get_text_all(), no temp files.
    Scroll position is saved before and restored after the reload.
    """

    if not ed_self:
        msg_box(_("No editor found"), MB_OK + MB_ICONERROR)
        return

    h_dlg = _get_preview_dialog()
    if not h_dlg:
        return

    h_md = dlg_proc(h_dlg, DLG_CTL_HANDLE, name='markdown1')
    scroll_y = 0
    if h_md:
        scroll_y = md_proc(h_md, MD_GET_SCROLL_Y) or 0

    _load_markdown_editor(ed_self, h_dlg)
    _set_preview_cap(h_dlg, ed_self)

    if h_md and scroll_y:
        md_proc(h_md, MD_SET_SCROLL_Y, scroll_y)

    if not _is_dlg_visible(h_dlg):
        dlg_proc(h_dlg, DLG_SHOW_NONMODAL)


def _load_markdown_editor(ed_self, h_dlg: int) -> None:
    """Load markdown into md_view — pre-processes SVG images (md_view doesn't support .svg)."""
    h_md = dlg_proc(h_dlg, DLG_CTL_HANDLE, name='markdown1')
    if not h_md:
        return
    fn = ed_self.get_prop(PROP_FN, '')
    md_proc(h_md, MD_SET_FOLDER, os.path.dirname(fn) if fn else '')

    line_count = ed_self.get_line_count()
    # DRY: single call instead of if/else
    md_proc(h_md, MD_SET_FENCED_HL, line_count <= opt_fenced_hl_max_lines)

    if fn and os.path.isfile(fn):
        # Read from disk, pre-process SVG, set via MD_SET_TEXT
        with open(fn, 'r', encoding='utf-8') as fh:
            text = fh.read()
        text = _preprocess_markdown(text)
        md_proc(h_md, MD_SET_TEXT, text)
    else:
        # Unnamed buffer — use MD_LOAD_EDITOR directly (no SVG pre-processing possible)
        md_proc(h_md, MD_LOAD_EDITOR, ed_self.get_prop(PROP_HANDLE_SELF))


def run_preview_text(text: str, ed_self=None) -> None:
    """Preview markdown text (e.g. selection) in md_view (no temp files)."""
    if not text or not text.strip():
        return
    h_dlg = _get_preview_dialog()
    if not h_dlg:
        return

    h_md = dlg_proc(h_dlg, DLG_CTL_HANDLE, name='markdown1')
    scroll_y = 0
    if h_md:
        scroll_y = md_proc(h_md, MD_GET_SCROLL_Y) or 0
        fn = ed_self.get_prop(PROP_FN, '') if ed_self else ''
        md_proc(h_md, MD_SET_FOLDER, os.path.dirname(fn) if fn else '')
        md_proc(h_md, MD_SET_FENCED_HL, True)
        md_proc(h_md, MD_SET_TEXT, text)

    _set_preview_cap(h_dlg, ed_self) if ed_self else None

    if h_md and scroll_y:
        md_proc(h_md, MD_SET_SCROLL_Y, scroll_y)

    if not _is_dlg_visible(h_dlg):
        dlg_proc(h_dlg, DLG_SHOW_NONMODAL)


def _check_preview_after_close(tag='', info='') -> None:
    """Timer callback after a Markdown tab finished closing.

    The next active tab is only known once the close completed, so this runs
    deferred: refresh the preview for the newly active Markdown tab, or close
    the preview dialog when no Markdown tabs remain.
    """
    global _H_DLG
    if not _H_DLG:
        return
    if ed.get_prop(PROP_LEXER_FILE, '') == 'Markdown':
        run_preview(ed)
        return
    if not any(Editor(h).get_prop(PROP_LEXER_FILE, '') == 'Markdown'
               for h in ed_handles()):
        dlg_proc(_H_DLG, DLG_FREE)
        _H_DLG = None


class Command:
    """CudaText command and event handlers for Markdown Fast Preview."""

    menu_inited = False

    def __init__(self) -> None:
        """Initialize plugin: copy defaults on first run, load options into globals."""
        _copy_default_settings()
        self._load_options()

    def _load_options(self) -> None:
        """Load settings from JSON into global option variables (called once at startup)."""
        global opt_dialog_caption, opt_dialog_x, opt_dialog_y
        global opt_dialog_width, opt_dialog_height, opt_dialog_taskbar
        global opt_md_view_font_size, opt_md_view_font_windows
        global opt_md_view_font_linux, opt_md_view_font_macos
        global opt_fenced_hl_max_lines, opt_live_preview

        data = _load_json(SETTINGS_FILE)
        if not data:
            data = _load_json(DEFAULT_SETTINGS_FILE)

        opt_dialog_caption = data.get('dialog_caption', 'Markdown Fast Preview')
        opt_dialog_x = data.get('dialog_x', 100)
        opt_dialog_y = data.get('dialog_y', 100)
        opt_dialog_width = data.get('dialog_width', 800)
        opt_dialog_height = data.get('dialog_height', 600)
        opt_dialog_taskbar = data.get('dialog_taskbar', 2)
        opt_md_view_font_size = data.get('md_view_font_size', 10)
        opt_md_view_font_windows = data.get('md_view_font_windows', 'Consolas')
        opt_md_view_font_linux = data.get('md_view_font_linux', 'DejaVu Sans Mono')
        opt_md_view_font_macos = data.get('md_view_font_macos', 'Menlo')
        opt_fenced_hl_max_lines = data.get('fenced_hl_max_lines', 500)
        opt_live_preview = data.get('live_preview', False)

    def run(self) -> None:
        """Preview markdown in the md_view dlg_proc window."""
        run_preview(ed)

    def toggle_live_preview(self) -> None:
        """Toggle live preview on-the-fly."""
        global opt_live_preview
        new_value = not opt_live_preview
        opt_live_preview = new_value
        data = _load_json(SETTINGS_FILE)
        data['live_preview'] = new_value
        _save_json(SETTINGS_FILE, data)
        state = "ON" if new_value else "OFF"
        msg_box(_("Live Preview: {}").format(state), MB_OK + MB_ICONINFO)
        if new_value:
            run_preview(ed)

    def config(self) -> None:
        """Open plugin settings dialog."""
        _copy_default_settings()
        file_open(str(SETTINGS_FILE))

    def on_change_slow(self, ed_self=None) -> None:
        """Called on editor text change pause - live preview only when enabled."""
        if not opt_live_preview:
            return
        if _H_DLG:
            _save_dialog_size_pos(_H_DLG)
        run_preview(ed_self)

    def on_save(self, ed_self) -> None:
        """Called on file save - save dialog size/pos if preview is open."""
        if _H_DLG:
            _save_dialog_size_pos(_H_DLG)

    def on_close(self, ed_self) -> None:
        """Called on editor close - save dialog size/pos, update/close preview."""
        if _H_DLG:
            _save_dialog_size_pos(_H_DLG)

        # ed_self is the editor being closed; the tab that gets activated next
        # is only known after the close completes, so defer the re-check
        # (one-shot timer).
        if _H_DLG and ed_self.get_prop(PROP_LEXER_FILE, '') == 'Markdown':
            timer_proc(TIMER_START_ONE, _check_preview_after_close, 100)

    def on_lexer(self, ed_self) -> None:
        """Called on lexer change - no auto-preview."""
        pass

    def on_start2(self, ed_self=None) -> None:
        """Called on CudaText startup, after session/command-line files are
        loaded - auto-preview active Markdown tab if open.

        Note: CudaText always calls on_start/on_start2 with ed_self=None
        (they are app-level events without an editor), so the current editor
        must be taken from the global 'ed' object.
        """
        if ed.get_prop(PROP_LEXER_FILE, '') == 'Markdown':
            run_preview(ed)

    def run_sel(self) -> None:
        """Preview selected text/word from editor in md_view."""
        ed_sel = ed.get_text_sel()
        if not ed_sel.strip():
            carets = ed.get_carets()
            if not carets:
                msg_box(_("No selection found"), MB_OK + MB_ICONINFO)
                return
            inf = carets[0]
            x0, y0 = inf[0], inf[1]
            text = ed.get_text_line(y0)
            if x0 < len(text):
                x1 = x0
                while x1 > 0 and _is_word_char(text[x1 - 1]):
                    x1 -= 1
                x2 = x0
                while x2 < len(text) and _is_word_char(text[x2]):
                    x2 += 1
                ed_sel = text[x1:x2]
        if not ed_sel.strip():
            msg_box(_("No selection found"), MB_OK + MB_ICONINFO)
            return
        run_preview_text(ed_sel, ed)
