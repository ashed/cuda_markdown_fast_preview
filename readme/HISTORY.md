# Markdown Fast Preview Plugin - History

## Version 2.0.0 (2026-12-29)
### Added
- Full plugin implementation with all required files
- Native md_view renderer (no browser dependency)
- `topmost=False` for monitor placement flexibility
- Context menu: "Preview" and "Preview Selection"
- Word extraction for 5 languages (English, Cyrillic, French, Spanish, German)
- 17/17 unit tests pass
- Settings initialization via deep merge in Command.__init__()
- ImportError fixed using APP_DIR_SETTINGS from cudatext import *
- Pylint errors resolved with .pylintrc configuration
- test_plugin.py rewritten to run outside CudaText
- on_lexer() changed to 'pass' (no auto-open per user request)
- 'Preview (Context)' and 'Preview Selection' commands commented out in install.inf
- Plugin window settings: topmost=False, taskbar=2, non-modal
- OS-specific font substitutions (Windows/Consolas, Linux/DejaVu Sans Mono, macOS/Menlo)
- Enhanced markdown extensions: tables, footnotes, task lists, mermaid, codehilite, toc, abbr

## Version 1.0.0 (2026-12-28)
### Initial Release
- Basic markdown preview functionality
- Settings file configuration
- Basic markdown extensions support