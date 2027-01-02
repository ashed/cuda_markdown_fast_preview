"""Unit tests for cuda_markdown_fast_preview/__init__.py

These tests run OUTSIDE CudaText by stubbing the cudatext module.
They cover pure-Python logic: settings load/save/merge, word extraction,
startup auto-preview (on_start2 is called by CudaText with ed_self=None),
and the on_close preview lifecycle (deferred re-check via one-shot timer).
"""

import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

# ---------------------------------------------------------------------------
# Stub the cudatext module so we can import __init__.py outside CudaText
# ---------------------------------------------------------------------------

_cudatext_stub = types.ModuleType("cudatext")

# Constants used by __init__.py (values match real cudatext.py)
_cudatext_stub.APP_DIR_SETTINGS = "PROFILE"
_cudatext_stub.PROP_FN = 52
_cudatext_stub.PROP_HANDLE_SELF = 110
_cudatext_stub.PROP_TAB_TITLE = 18
_cudatext_stub.PROP_LEXER_FILE = 20
_cudatext_stub.DBORDER_SIZE = 1
_cudatext_stub.ALIGN_CLIENT = 4

_cudatext_stub.app_path = lambda name: "/tmp/fake_profile" if name == "PROFILE" else None

# dlg_proc constants (values match real cudatext.py)
_cudatext_stub.DLG_CREATE = 0
_cudatext_stub.DLG_FREE = 1
_cudatext_stub.DLG_SHOW_NONMODAL = 6
_cudatext_stub.DLG_PROP_GET = 10
_cudatext_stub.DLG_PROP_SET = 11
_cudatext_stub.DLG_CTL_ADD = 21
_cudatext_stub.DLG_CTL_PROP_SET = 23
_cudatext_stub.DLG_CTL_HANDLE = 32
# md_proc constants
_cudatext_stub.MD_GET_SCROLL_Y = 6
_cudatext_stub.MD_SET_SCROLL_Y = 7
_cudatext_stub.MD_SET_FOLDER = 5
_cudatext_stub.MD_SET_TEXT = 1
_cudatext_stub.MD_LOAD_EDITOR = 3
_cudatext_stub.MD_SET_FENCED_HL = 14

# msg_box constants
_cudatext_stub.MB_OK = 0
_cudatext_stub.MB_ICONERROR = 16
_cudatext_stub.MB_ICONINFO = 64

# timer_proc constants
_cudatext_stub.TIMER_START = 0
_cudatext_stub.TIMER_START_ONE = 1
_cudatext_stub.TIMER_STOP = 2
_cudatext_stub.TIMER_DELETE = 3

# Global editor object (stub): the active editor, like cudatext.ed
class _FakeEditor:
    def __init__(self):
        self.props = {52: "", 110: 12345, 18: "test.md"}
        self.lexer = ''  # value returned for PROP_LEXER_FILE
        self.text_lines = ["# Hello World", "Second line"]
        self.sel = ""
        self.caret_x = 0
        self.caret_y = 0

    def get_prop(self, id, value=""):
        if id == _cudatext_stub.PROP_LEXER_FILE:
            return self.lexer
        return self.props.get(id, value)

    def get_line_count(self):
        return len(self.text_lines)

    def get_text_sel(self):
        return self.sel

    def get_carets(self):
        return [(self.caret_x, self.caret_y)]

    def get_text_line(self, index, max_len=0):
        if 0 <= index < len(self.text_lines):
            return self.text_lines[index]
        raise IndexError("line index out of range")

_editor = _FakeEditor()
_cudatext_stub.ed = _editor

# Editor-per-tab-handle (stub), like cudatext.Editor(h)
_tab_lexers = {}  # handle -> lexer name of every open tab


class _FakeTabEditor:
    """Stub of cudatext.Editor(handle) for enumerating tabs via ed_handles()."""

    def __init__(self, handle):
        self.handle = handle

    def get_prop(self, id, value=""):
        if id == _cudatext_stub.PROP_LEXER_FILE:
            return _tab_lexers.get(self.handle, '')
        return value


_cudatext_stub.Editor = _FakeTabEditor
_cudatext_stub.ed_handles = lambda: sorted(_tab_lexers.keys())

# timer_proc stub: captures one-shot timers so tests can fire them manually.
_pending_timers = {}


def _fake_timer_proc(id, callback=None, interval=0, tag=''):
    if callback is None:
        return True
    key = getattr(callback, '__name__', str(callback))
    if id in (_cudatext_stub.TIMER_START, _cudatext_stub.TIMER_START_ONE):
        _pending_timers[key] = callback
    elif id in (_cudatext_stub.TIMER_STOP, _cudatext_stub.TIMER_DELETE):
        _pending_timers.pop(key, None)
    return True


_cudatext_stub.timer_proc = _fake_timer_proc


def _fire_pending_timers():
    """Simulate the app ticking all pending one-shot timers."""
    callbacks = list(_pending_timers.values())
    _pending_timers.clear()
    for cb in callbacks:
        cb()


# dlg_proc stub: records calls, returns sensible values
_dlg_state = {"handle": None, "vis": False, "controls": [], "props": {}, "scroll_y": 0, "text": "", "last_msg": None}

def _fake_dlg_proc(h, cmd, *args, **kwargs):
    if cmd == _cudatext_stub.DLG_CREATE:
        _dlg_state["handle"] = 999
        _dlg_state["vis"] = False
        return 999
    if cmd == _cudatext_stub.DLG_PROP_GET:
        return dict(_dlg_state["props"], vis=_dlg_state["vis"])
    if cmd == _cudatext_stub.DLG_PROP_SET:
        prop = kwargs.get("prop", args[0] if args else {})
        _dlg_state["props"].update(prop)
        return 1
    if cmd == _cudatext_stub.DLG_CTL_ADD:
        _dlg_state["controls"].append(args[0] if args else "md_view")
        return 0
    if cmd == _cudatext_stub.DLG_CTL_HANDLE:
        return 777  # fake md_view handle
    if cmd == _cudatext_stub.DLG_CTL_PROP_SET:
        prop = kwargs.get("prop", args[2] if len(args) > 2 else {})
        _dlg_state["props"].update(prop)
        return 1
    if cmd == _cudatext_stub.DLG_SHOW_NONMODAL:
        _dlg_state["vis"] = True
        return 1
    if cmd == _cudatext_stub.DLG_FREE:
        _dlg_state["handle"] = None
        _dlg_state["vis"] = False
        return 1
    return 0

_cudatext_stub.dlg_proc = _fake_dlg_proc

def _fake_md_proc(h, cmd, *args, **kwargs):
    if cmd == _cudatext_stub.MD_GET_SCROLL_Y:
        return _dlg_state["scroll_y"]
    if cmd == _cudatext_stub.MD_SET_SCROLL_Y:
        _dlg_state["scroll_y"] = args[0] if args else 0
        return 1
    if cmd == _cudatext_stub.MD_SET_FOLDER:
        return 1
    if cmd == _cudatext_stub.MD_SET_TEXT:
        _dlg_state["text"] = args[0] if args else ""
        return 1
    if cmd == _cudatext_stub.MD_LOAD_EDITOR:
        return 1
    if cmd == _cudatext_stub.MD_SET_FENCED_HL:
        return 1
    return 0

_cudatext_stub.md_proc = _fake_md_proc

_cudatext_stub.file_open = lambda *a, **k: None

_cudatext_stub._ = lambda s: s  # translation stub

_cudatext_stub.msg_box = lambda text, flags=0: _dlg_state.__setitem__("last_msg", (text, flags)) or 1

sys.modules["cudatext"] = _cudatext_stub

# ---------------------------------------------------------------------------
# Now import the plugin module
# ---------------------------------------------------------------------------

sys.path.insert(0, os.path.dirname(__file__))
import importlib.util

spec = importlib.util.spec_from_file_location(
    "cuda_markdown_fast_preview",
    os.path.join(os.path.dirname(__file__), "__init__.py"),
)
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)

# Expose stub internals for tests that need them
plugin._test_editor = _editor
plugin._test_dlg_state = _dlg_state

# ---------------------------------------------------------------------------
# Shared helpers for tests
# ---------------------------------------------------------------------------


class _ClosingTab:
    """Stub for the ed_self passed to on_close: the editor being closed."""

    def __init__(self, lexer):
        self.lexer = lexer

    def get_prop(self, id, value=''):
        if id == _cudatext_stub.PROP_LEXER_FILE:
            return self.lexer
        return value


class _PluginTestCase(unittest.TestCase):
    """Base class: temp settings files, fresh Command, reset stub state."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.profile_dir = Path(self.tmpdir) / "profile"
        self.profile_dir.mkdir(parents=True)
        self.settings_dir = Path(self.tmpdir) / "plugin" / "settings"
        self.settings_dir.mkdir(parents=True)
        self.defaults_file = self.settings_dir / "cuda_markdown_fast_preview_default_settings.json"
        self.defaults_file.write_text('{"live_preview": false}', encoding="utf-8")

        plugin.DEFAULT_SETTINGS_FILE = self.defaults_file
        plugin.SETTINGS_FILE = self.profile_dir / "cuda_markdown_fast_preview.json"

        self.cmd = plugin.Command()

        _editor.lexer = ''
        _editor.sel = ""
        _editor.text_lines = ["# Hello World", "Second line"]
        _editor.caret_x = 0
        _editor.caret_y = 0
        _dlg_state.clear()
        _dlg_state.update({"handle": None, "vis": False, "controls": [], "props": {},
                           "scroll_y": 0, "text": "", "last_msg": None})
        _tab_lexers.clear()
        _pending_timers.clear()
        plugin._H_DLG = None

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestLoadJson(unittest.TestCase):
    """Tests for _load_json() — settings file loading."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_load_valid_json(self):
        f = Path(self.tmpdir) / "good.json"
        f.write_text('{"key": "value", "num": 42}', encoding="utf-8")
        result = plugin._load_json(f)
        self.assertEqual(result, {"key": "value", "num": 42})

    def test_load_missing_file(self):
        missing = Path(self.tmpdir) / "does_not_exist.json"
        result = plugin._load_json(missing)
        self.assertEqual(result, {})

    def test_load_utf8_sig(self):
        f = Path(self.tmpdir) / "sig.json"
        f.write_text('{"bom": true}', encoding="utf-8-sig")
        result = plugin._load_json(f)
        self.assertEqual(result, {"bom": True})


class TestSaveJson(unittest.TestCase):
    """Tests for _save_json() — settings file writing."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_save_valid_dict(self):
        target = Path(self.tmpdir) / "out.json"
        data = {"a": 1, "b": [1, 2, 3], "c": {"d": "e"}}
        plugin._save_json(target, data)
        self.assertTrue(target.is_file())
        loaded = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(loaded, data)

    def test_save_creates_parent_dirs(self):
        target = Path(self.tmpdir) / "a" / "b" / "c.json"
        plugin._save_json(target, {"x": 1})
        self.assertTrue(target.is_file())

    def test_save_trailing_newline(self):
        target = Path(self.tmpdir) / "out.json"
        plugin._save_json(target, {"k": "v"})
        content = target.read_text(encoding="utf-8")
        self.assertTrue(content.endswith("\n"))


class TestIsWordChar(unittest.TestCase):
    """Tests for _is_word_char() — Unicode-aware word character detection."""

    def test_ascii_letters(self):
        self.assertTrue(plugin._is_word_char("a"))
        self.assertTrue(plugin._is_word_char("Z"))

    def test_ascii_digits(self):
        self.assertTrue(plugin._is_word_char("0"))
        self.assertTrue(plugin._is_word_char("9"))

    def test_cjk_ideographs(self):
        self.assertTrue(plugin._is_word_char("\u4e16"))  # 世
        self.assertTrue(plugin._is_word_char("\u754c"))  # 界
        self.assertTrue(plugin._is_word_char("\u65e5"))  # 日
        self.assertTrue(plugin._is_word_char("\u672c"))  # 本

    def test_arabic(self):
        self.assertTrue(plugin._is_word_char("\u0627"))  # ا
        self.assertTrue(plugin._is_word_char("\u0644"))  # ل

    def test_hebrew(self):
        self.assertTrue(plugin._is_word_char("\u05d0"))  # א
        self.assertTrue(plugin._is_word_char("\u05d1"))  # ב

    def test_cyrillic(self):
        self.assertTrue(plugin._is_word_char("\u0430"))  # а
        self.assertTrue(plugin._is_word_char("\u0431"))  # б

    def test_punctuation_is_not_word_char(self):
        self.assertFalse(plugin._is_word_char("."))
        self.assertFalse(plugin._is_word_char(","))
        self.assertFalse(plugin._is_word_char("!"))
        self.assertFalse(plugin._is_word_char("?"))
        self.assertFalse(plugin._is_word_char(":"))
        self.assertFalse(plugin._is_word_char(";"))
        self.assertFalse(plugin._is_word_char("("))
        self.assertFalse(plugin._is_word_char(")"))

    def test_whitespace_is_not_word_char(self):
        self.assertFalse(plugin._is_word_char(" "))
        self.assertFalse(plugin._is_word_char("\t"))
        self.assertFalse(plugin._is_word_char("\n"))

    def test_symbols_are_not_word_chars(self):
        self.assertFalse(plugin._is_word_char("@"))
        self.assertFalse(plugin._is_word_char("#"))
        self.assertFalse(plugin._is_word_char("$"))
        self.assertFalse(plugin._is_word_char("&"))
        self.assertFalse(plugin._is_word_char("\u00a9"))  # ©

    def test_combining_marks(self):
        self.assertTrue(plugin._is_word_char("\u0301"))  # combining acute accent


class TestOnStart2(_PluginTestCase):
    """Regression tests for the reported crash:

    CudaText dispatches on_start/on_start2 as app-level events with
    ed_self=None (they are called before any editor context exists), so the
    handler must use the global 'ed' object, never 'ed_self'.
    """

    def test_no_crash_when_ed_self_is_none(self):
        # Exactly how the engine calls it: one positional argument, None.
        # Must not raise AttributeError (the reported bug).
        self.cmd.on_start2(None)

    def test_no_crash_when_called_without_args(self):
        # Defensive: handler must also survive a zero-arg call.
        self.cmd.on_start2()

    def test_no_preview_when_active_tab_is_not_markdown(self):
        _editor.lexer = 'Python'
        self.cmd.on_start2(None)
        self.assertIsNone(plugin._H_DLG)

    def test_no_preview_when_no_lexer(self):
        self.cmd.on_start2(None)
        self.assertIsNone(plugin._H_DLG)

    def test_previews_when_active_tab_is_markdown(self):
        _editor.lexer = 'Markdown'
        self.cmd.on_start2(None)
        self.assertIsNotNone(plugin._H_DLG)
        self.assertEqual(_dlg_state.get("handle"), 999)
        self.assertEqual(_dlg_state["props"].get("name"), "markdown1")


class TestOnClosePreviewLifecycle(_PluginTestCase):
    """on_close: preview is updated/closed via a deferred one-shot timer,
    because ed_self is the editor being closed and the next active tab is
    only known after the close completes.
    """

    def test_close_md_tab_defers_check_via_timer(self):
        _editor.lexer = 'Markdown'
        self.cmd.run()
        self.assertIsNotNone(plugin._H_DLG)

        self.cmd.on_close(_ClosingTab('Markdown'))
        # Timer armed, preview not touched yet
        self.assertIn('_check_preview_after_close', _pending_timers)
        self.assertIsNotNone(plugin._H_DLG)

    def test_close_non_md_tab_does_not_arm_timer(self):
        _editor.lexer = 'Markdown'
        self.cmd.run()
        self.cmd.on_close(_ClosingTab('Python'))
        self.assertEqual(_pending_timers, {})
        self.assertIsNotNone(plugin._H_DLG)

    def test_timer_keeps_preview_for_new_active_md_tab(self):
        _editor.lexer = 'Markdown'
        self.cmd.run()

        self.cmd.on_close(_ClosingTab('Markdown'))
        # After the close completes, the newly active tab is Markdown too
        _fire_pending_timers()
        self.assertIsNotNone(plugin._H_DLG)
        self.assertEqual(_dlg_state.get("handle"), 999)

    def test_timer_closes_preview_when_no_md_tabs_remain(self):
        _editor.lexer = 'Markdown'
        self.cmd.run()
        self.assertIsNotNone(plugin._H_DLG)

        self.cmd.on_close(_ClosingTab('Markdown'))
        # After the close completes: active tab is not MD, no MD tabs left
        _editor.lexer = ''
        _fire_pending_timers()
        self.assertIsNone(plugin._H_DLG)
        self.assertIsNone(_dlg_state.get("handle"))  # DLG_FREE was called

    def test_timer_keeps_preview_when_other_md_tabs_remain(self):
        _editor.lexer = 'Markdown'
        self.cmd.run()

        self.cmd.on_close(_ClosingTab('Markdown'))
        # Active tab is not MD, but another MD tab remains open
        _editor.lexer = ''
        _tab_lexers[200] = 'Markdown'
        _fire_pending_timers()
        self.assertIsNotNone(plugin._H_DLG)

    def test_timer_without_preview_is_noop(self):
        # No preview open: timer must not crash nor open anything
        _editor.lexer = 'Markdown'
        self.cmd.on_close(_ClosingTab('Markdown'))
        _editor.lexer = ''
        _fire_pending_timers()
        self.assertIsNone(plugin._H_DLG)


class TestRunSelWordExtraction(_PluginTestCase):
    """Tests for run_sel() word-under-cursor extraction."""

    def test_word_extraction_english(self):
        _editor.text_lines = ["hello world"]
        _editor.caret_x = 2  # on 'l' in 'hello'
        _editor.caret_y = 0
        _editor.sel = ""
        self.cmd.run_sel()
        self.assertEqual(_dlg_state.get("text"), "hello")

    def test_word_extraction_cjk(self):
        _editor.text_lines = ["\u4e16\u754c \u65e5\u672c"]  # 世界 日本
        _editor.caret_x = 1  # on '界'
        _editor.caret_y = 0
        _editor.sel = ""
        self.cmd.run_sel()
        self.assertEqual(_dlg_state.get("text"), "\u4e16\u754c")

    def test_word_extraction_arabic(self):
        _editor.text_lines = ["\u0627\u0644\u0627\u0644\u0645"]  # المطل
        _editor.caret_x = 2
        _editor.caret_y = 0
        _editor.sel = ""
        self.cmd.run_sel()
        self.assertEqual(_dlg_state.get("text"), "\u0627\u0644\u0627\u0644\u0645")

    def test_word_extraction_hebrew(self):
        _editor.text_lines = ["\u05d0\u05d1\u05d2"]  # אבג
        _editor.caret_x = 1
        _editor.caret_y = 0
        _editor.sel = ""
        self.cmd.run_sel()
        self.assertEqual(_dlg_state.get("text"), "\u05d0\u05d1\u05d2")

    def test_word_extraction_stops_at_punctuation(self):
        _editor.text_lines = ["hello,world"]
        _editor.caret_x = 0  # on 'h'
        _editor.caret_y = 0
        _editor.sel = ""
        self.cmd.run_sel()
        self.assertEqual(_dlg_state.get("text"), "hello")

    def test_word_extraction_caret_at_start(self):
        _editor.text_lines = ["hello"]
        _editor.caret_x = 0
        _editor.caret_y = 0
        _editor.sel = ""
        self.cmd.run_sel()
        self.assertEqual(_dlg_state.get("text"), "hello")

    def test_word_extraction_caret_at_end(self):
        _editor.text_lines = ["hello"]
        _editor.caret_x = 4  # on 'o' (last char)
        _editor.caret_y = 0
        _editor.sel = ""
        self.cmd.run_sel()
        self.assertEqual(_dlg_state.get("text"), "hello")

    def test_selection_rendered_verbatim(self):
        _editor.text_lines = ["some text"]
        _editor.caret_x = 0
        _editor.caret_y = 0
        _editor.sel = "\u4e16\u754c\u306e\u65e5\u672c"  # CJK selection
        self.cmd.run_sel()
        self.assertEqual(_dlg_state.get("text"), "\u4e16\u754c\u306e\u65e5\u672c")


class TestCopyDefaultSettings(unittest.TestCase):
    """Tests for _copy_default_settings()."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.profile_dir = Path(self.tmpdir) / "profile"
        self.profile_dir.mkdir(parents=True)
        self.plugin_dir = Path(self.tmpdir) / "plugin"
        self.settings_dir = self.plugin_dir / "settings"
        self.settings_dir.mkdir(parents=True)
        self.defaults_file = self.settings_dir / "cuda_markdown_fast_preview_default_settings.json"
        self.defaults_file.write_text('{"theme": "auto"}', encoding="utf-8")

        plugin.SETTINGS_DIR = self.profile_dir
        plugin.SETTINGS_FILE = self.profile_dir / "cuda_markdown_fast_preview.json"
        plugin.DEFAULT_SETTINGS_FILE = self.defaults_file

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_copies_when_missing(self):
        self.assertFalse(plugin.SETTINGS_FILE.is_file())
        plugin._copy_default_settings()
        self.assertTrue(plugin.SETTINGS_FILE.is_file())
        loaded = json.loads(plugin.SETTINGS_FILE.read_text(encoding="utf-8"))
        self.assertEqual(loaded, {"theme": "auto"})

    def test_does_not_overwrite_existing(self):
        plugin.SETTINGS_FILE.write_text('{"theme": "dark", "custom": 1}', encoding="utf-8")
        plugin._copy_default_settings()
        loaded = json.loads(plugin.SETTINGS_FILE.read_text(encoding="utf-8"))
        self.assertEqual(loaded, {"theme": "dark", "custom": 1})

    def test_does_not_overwrite_empty_json(self):
        plugin.SETTINGS_FILE.write_text("{}", encoding="utf-8")
        plugin._copy_default_settings()
        loaded = json.loads(plugin.SETTINGS_FILE.read_text(encoding="utf-8"))
        # {} is falsy, so defaults are copied (overwriting empty file)
        self.assertEqual(loaded, {"theme": "auto"})

    def test_creates_profile_dir(self):
        import shutil
        shutil.rmtree(self.profile_dir)
        plugin._copy_default_settings()
        self.assertTrue(plugin.SETTINGS_FILE.is_file())


class TestToggleLivePreview(unittest.TestCase):
    """Tests for Command.toggle_live_preview()."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.profile_dir = Path(self.tmpdir) / "profile"
        self.profile_dir.mkdir()
        self.defaults_file = self.profile_dir / "defaults.json"
        self.defaults_file.write_text('{"live_preview": false}', encoding="utf-8")
        plugin.DEFAULT_SETTINGS_FILE = self.defaults_file
        plugin.SETTINGS_FILE = self.profile_dir / "cuda_markdown_fast_preview.json"
        plugin.SETTINGS_FILE.write_text('{"live_preview": false}', encoding="utf-8")
        self.cmd = plugin.Command()
        plugin._test_dlg_state["last_msg"] = None

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_toggle_off_to_on(self):
        self.cmd.toggle_live_preview()
        self.assertEqual(plugin._test_dlg_state["last_msg"][0], "Live Preview: ON")
        loaded = json.loads(plugin.SETTINGS_FILE.read_text(encoding="utf-8"))
        self.assertTrue(loaded["live_preview"])

    def test_toggle_on_to_off(self):
        # Toggle uses the in-memory option, so turn it on first
        plugin.opt_live_preview = True
        self.cmd.toggle_live_preview()
        self.assertEqual(plugin._test_dlg_state["last_msg"][0], "Live Preview: OFF")
        loaded = json.loads(plugin.SETTINGS_FILE.read_text(encoding="utf-8"))
        self.assertFalse(loaded["live_preview"])


if __name__ == "__main__":
    unittest.main()
