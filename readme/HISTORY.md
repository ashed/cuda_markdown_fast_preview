# Markdown Fast Preview Plugin - History

## Version 2.1.4 (2027-01-02)
+ fix: "Unknown picture extension" for SVG images — `_load_markdown_editor()` now reads the file from disk, pre-processes `![alt](file.svg)`, `![alt](file.svg "title")`, and `<img src="file.svg">` via `_preprocess_markdown()` (md_view native renderer doesn't support .svg), and loads via `MD_SET_TEXT` instead of `MD_LOAD_EDITOR`. Unnamed buffers fall back to `MD_LOAD_EDITOR`.
+ add: `import re`. Improved regex to handle SVG with title attributes and HTML tags.
+ fix: `fenced_hl_max_lines` logic fixed — `md_proc`(`h_md`, `MD_SET_FENCED_HL`, `line_count` <= `opt_fenced_hl_max_lines`) — syntax highlighting is ON when line count ≤ max, OFF when exceeding it.
- del: `opt_dialog_border` — dialog always uses `DBORDER_SIZE` (resizable border on Win10), no longer reads/saves `dialog_border` from settings.
- del: `opt_dialog_topmost` — topmost prop no longer applied, so preview dialog doesn't float above the main CudaText window.
- del: opt_dialog_vis — dialog is visible by default; only `toggle_live_preview`, tab-switching, or tab-close hides/shows it.
- del: opt_dialog_autosize — autosize prop no longer applied.
- del: unused opt_theme / opt_themes — were never read by any code.
+ add: Flicker fix — added `_is_dlg_visible(h_dlg)` helper; `DLG_SHOW_NONMODAL` is only called when the dialog is not already visible, so content updates silently without window flashing.
+ add: `x`/`y`/`w`/`h` `save`/`restore` — `_save_dialog_size_pos()` saves geometry on `on_close()`, `on_save()`, and `on_change_slow()` (when live_preview is ON), and persists immediately to settings JSON. `_create_preview_dialog()` restores it on creation.


## Version 2.1.3 (2026-12-31)
+ add: save/restore dialog size and position — x, y, w, h saved on dialog close, restored on next dialog creation; persisted via global opt_dialog_x/y/width/height loaded from settings JSON
+ change: DRY fenced_hl_max_lines — single `md_proc(h_md, MD_SET_FENCED_HL, line_count <= opt_fenced_hl_max_lines)` call (HL on when line count <= max)
* change: settings simplified — deleted _get_settings() and _deep_merge(); all settings loaded once from JSON into global `opt_*` variables in Command.__init__(); no per-call settings re-read
+ add: on_close handles Markdown tab closure — saves dialog size/pos; if closing tab is MD and next active tab is also MD, shows preview for that tab; otherwise closes preview dialog
- del: _open and _open_builtin — both were useless wrappers that just called open() directly with no added value.
- del: fallback 'editor' control in _create_preview_dialog — md_view is always available in CudaText 1.0.487+; no fallback needed.
- del: dialog_border, dialog_topmost, dialog_vis, dialog_autosize options — always use DBORDER_SIZE border, no topmost/vis/autosize props applied
- del: unused opt_theme / opt_themes globals — were never read by any code.
* fix: preview dialog flicker — DLG_SHOW_NONMODAL only called when dialog not already visible; content updates silently
* fix: install.inf api version — 1.0.483 → 1.0.487
+ change: on_save docstring — now reads "Called on file save - no action needed." instead of the misleading "Save options" (the body is just pass).
* fix: Access violation in run/on_close — on_close() used global `ed` instead of `ed_self` for PROP_LEXER_FILE and run_preview(ed); fixed to use ed_self throughout. run_preview_text() guards _set_preview_cap() call with `if ed_self else None` to prevent AV when ed_self is None.
- del: all if ed_self is None: ed_self = ed checks removed. They add noise without providing real value since ed is always available as a global in CudaText plugins.


## Version 2.1.2 (2026-12-30)
+ add: toggle_live_preview command — new install.inf [item3] 'Markdown Fast Preview\Toggle Live Preview' → method=toggle_live_preview (lexers=Markdown); events moved to [item4]; when toggled ON immediately force-runs run_preview(ed) so current document is rendered without waiting for next text-change pause
+ add: live_preview setting (default false) — gates on_change_slow live preview so preview only auto-updates when user enables it
+ fix: ImportError on startup — `from cudatext import _` replaced with local `_` stub (identity function); CudaText's `cudatext.py` does not export `_`; plugin now loads cleanly on all events (on_lexer, on_save, on_change_slow, run)
+ add: fenced_hl_max_lines setting (default 500) — if ed.get_line_count() exceeds this, md_proc(..., MD_SET_FENCED_HL, False) before MD_LOAD_EDITOR; otherwise True
+ add: scroll position restore — MD_GET_SCROLL_Y before reload, MD_SET_SCROLL_Y after, so preview scroll is preserved on re-render
* change: dialog cap uses PROP_TAB_TITLE (editor tab title) instead of scanning file headings — _set_preview_cap() reads editor tab title; _get_preview_caption() removed
* change: run_preview_text() now delegates to _load_markdown_editor() via MD_LOAD_EDITOR; _set_markdown_text() removed entirely (no more MD_SET_TEXT, no fallback editor control)
* change: on_change_slow re-enabled — calls run_preview() only when live_preview=true; no longer passes silently
* change: run_sel() word extraction is Unicode-aware — new _is_word_char() using unicodedata.category() (categories L, N, M) supporting CJK ideographs, Arabic, Hebrew, Cyrillic, Devanagari and all scripts; hardcoded charset removed
+ add: settings seeding — _copy_default_settings() copies bundled default from plugin/settings/cuda_markdown_fast_preview_default_settings.json to profile dir settings/cuda_markdown_fast_preview.json on first run; existing user settings never overwritten
* fix: DEFAULT_SETTINGS_FILE path — now PLUGIN_DIR / "settings" / "cuda_markdown_fast_preview_default_settings.json" (was pointing to root-level file that didn't exist)
- del: all try/except blocks from __init__.py per user request — they mask error codes; direct json.load()/shutil.copyfile()/write calls instead
+ add: test_plugin.py — 39 unit tests covering _load_json, _save_json, _deep_merge, _get_settings, _is_word_char, run_sel word extraction (English/CJK/Arabic/Hebrew/punctuation/caret edge cases), _copy_default_settings, toggle_live_preview; py_compile and ast.parse(feature_version=(3, 8)) pass

## Version 2.1.1 (2026-12-30)
- del: no auto-preview at all — CudaText hung on start because on_change_slow triggered run_preview (multiple preview windows) and on_tab_change re-rendered on tab switch
- del: on_change_slow body → 'pass' (preview rendered on demand only, per user request)
- del: on_tab_change method and its install.inf [item7] (events=on_tab_change)
- del: refresh_after_tab_switch setting from all 4 settings JSONs (no longer used)
* fix: install.inf [item3] events reduced to on_save,on_close

## Version 2.1.0 (2026-12-30)
- del: all try/except blocks from /cuda_markdown_fast_preview/__init__.py — they hid error codes. Removed 5 except handlers:
- del: _load_json() — direct path.open(...) / json.load(...), still returns {} only when the file does not exist
- del: run_preview() — get_text_all() guard
- del: Command.config() — file_open() guard
- del: Command.on_menu() — self.run() guard with traceback.print_exc()
- del: Command.on_click_right() — outer guard with traceback.print_exc() (body de-indented)
- del: Kept only try/finally blocks (no except, errors re-raised). py_compile passed.
- del: import sys and sys.path.insert from both installed and source __init__.py (CudaText rule: use from . import modulename for sibling modules; none needed). Standalone test_plugin.py and run_tests.py keep sys.path.insert for out-of-CudaText runs. No sys. left in either __init__.py; py_compile passed.
* fix: install.inf on_lexer event section in both installed and source copies — on_lexer does not support lexers=Markdown. Split into: [item3] on_change_slow,on_save,on_close + lexers=Markdown; [item4] on_menu,on_click_right + lexers=Markdown; new [item5] events=on_lexer with no lexers= (matching cuda_csv_hilite); # [item6] commented-out Preview (Context) in source. on_lexer() in __init__.py stays pass (no auto-open).
+ add: the preview dialog only once (DLG_CREATE) — added cached _H_DLG: Optional[int] = None, _create_preview_dialog() (dialog properties topmost=False, taskbar=2, vis=True, autosize=False; md_view control markdown1, ALIGN_CLIENT, Consolas 10; fallback editor control; on total failure DLG_FREE + msg_box) and _get_preview_dialog(). Subsequent runs only call DLG_SHOW_NONMODAL. Mock check: 3 runs → 1 DLG_CREATE, 3 DLG_SHOW_NONMODAL.
+ fix: replace MD_LOAD_FILE, ed.get_text_all() and temp files with MD_LOAD_EDITOR / MD_SET_TEXT — verified constants in /cudatext.py (MD_LOAD_EDITOR=3, MD_SET_FOLDER=5, MD_SET_TEXT=1, MD_LOAD_FILE=2) and CudaText usage examples. New _load_markdown_editor() calls MD_SET_FOLDER + MD_LOAD_EDITOR on PROP_HANDLE_SELF; run_preview() no longer reads text or creates temp files. Added run_preview_text() + _set_markdown_text() (MD_SET_TEXT) for selection preview; on_click_right() and run_sel() use it with no editor mutation/restoration. Mock check: 1 DLG_CREATE, 3 SHOW_NONMODAL, 2 MD_LOAD_EDITOR, 1 MD_SET_TEXT, 0 MD_LOAD_FILE; get_text_all/set_text/set_text_all forbidden.
+ check: Python 3.8 annotation compatibility + missing Tuple import — from __future__ import annotations (PEP 563) stringifies annotations; no PEP 585/604 syntax; ast.parse(feature_version=(3, 8)) and py_compile pass on all five plugin files. Fixed from typing import Any, Dict, Optional, Tuple in both __init__.py copies (_get_markdown_extensions() returns Tuple[list, dict, bool, bool]), resolving typing.get_type_hints() / mypy / pyright NameError. Windows CudaText bundles Python 3.8; Windows 10 has no system Python; Linux here uses Python 3.11.2.
- del: context menu commands Preview, Preview Selection
- del: Enhanced markdown extensions: tables, footnotes, task lists, mermaid, codehilite, toc, abbr
- del: preview_core.py, test_plugin.py, run_tests.py — obsolete HTML renderer, unused by __init__.py; removed together with the markdown/pygments imports they required (native md_view renders markdown, no HTML conversion).


## Version 2.0.0 (2026-12-29)
### Added
+ add: Full plugin implementation with all required files
+ add: Native md_view renderer (no browser dependency)
+ add: `topmost=False` for monitor placement flexibility
+ add: Context menu: "Preview" and "Preview Selection"
+ add: Word extraction for 5 languages (English, Cyrillic, French, Spanish, German)
+ add: 17/17 unit tests pass
+ add: Settings initialization via deep merge in Command.__init__()
+ add: ImportError fixed using APP_DIR_SETTINGS from cudatext import *
+ add: Pylint errors resolved with .pylintrc configuration
+ add: test_plugin.py rewritten to run outside CudaText
+ add: on_lexer() changed to 'pass' (no auto-open per user request)
+ add: 'Preview (Context)' and 'Preview Selection' commands commented out in install.inf
+ add: Plugin window settings: topmost=False, taskbar=2, non-modal
+ add: OS-specific font substitutions (Windows/Consolas, Linux/DejaVu Sans Mono, macOS/Menlo)
+ add: Enhanced markdown extensions: tables, footnotes, task lists, mermaid, codehilite, toc, abbr

## Version 1.0.0 (2026-12-28)
### Initial Release
+ add: Basic markdown preview functionality
+ add: Settings file configuration
+ add: Basic markdown extensions support
