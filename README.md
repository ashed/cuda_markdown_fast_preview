# Markdown Fast Preview Plugin

Markdown preview in an additional window without calling browser. Uses native `md_view` control renderer.

## Features

- **Native md_view renderer** - No browser dependency. Markdown displayed using CudaText's built-in `md_view` control.
- **Monitor placement flexibility** - Window can be placed on 2nd monitor or split between monitors.
- **Does not take focus** - `topmost=False` setting allows CudaText to stay on top while preview renders.
- **Non-modal window** - Returns immediately, doesn't block CudaText operations.
- **Never shows on taskbar** - `taskbar=2` configuration.

## Preview Methods

### Main Preview Command
- `Markdown Fast Preview → Preview` (Command palette or shortcut)
- Preview entire current document

### Context Menu
- Right-click on markdown text → `Markdown Fast Preview → Preview Selection`
- Preview selected text or word under cursor

### Keyboard Shortcut
- Configure your own shortcut in CudaText preferences

## Configuration

Settings located at:
- `/home/ashed/.config/cudatext/settings/cuda_markdown_fast_preview.json`

### Default Settings

| Setting | Default | Description |
|---|---|---|
| `dialog_topmost` | `false` | Don't take focus - CudaText stays on top |
| `dialog_taskbar` | `2` | Never show on taskbar |
| `md_view_font_name` | `Consolas` | Primary font for markdown viewer |
| `md_view_font_windows` | `Consolas` | Windows font substitution |
| `md_view_font_linux` | `DejaVu Sans Mono` | Linux font substitution |
| `md_view_font_macos` | `Menlo` | macOS font substitution |
| `markdown_extensions` | `[tables, footnotes, task_lists, mermaid, codehilite, toc, abbr]` | Enabled markdown extensions |

### OS-Specific Font Substitutions

The plugin supports different monospace fonts depending on the operating system:

- **Windows**: `Consolas` (default)
- **Linux**: `DejaVu Sans Mono` (default)
- **macOS**: `Menlo` (default)

Users can customize these in their settings file.

## Markdown Extensions Supported

The following extensions are enabled by default:

- `tables` - Table support
- `fenced_code_attributes` - Fenced code blocks with attributes
- `footnotes` - Footnote support
- `cuddled_code_blocks` - Cuddled code blocks
- `task_lists` - Task list support
- `mermaid` - Mermaid diagrams
- `codehilite` - Syntax highlighting
- `toc` - Table of contents with IDs
- `abbr` - Abbreviations

## Installation

1. Copy plugin directory to CudaText plugins folder:
   - Linux: `/home/ashed/.config/cudatext/plugins/`
   - Windows: `%APPDATA%\CudaText\plugins\`

2. Restart CudaText

3. The plugin is automatically loaded

## Usage

1. Open a Markdown file (`.md`, `.markdown`, `.mdown`)
2. Run command: `Markdown Fast Preview → Preview`
   - Or use context menu: Right-click → `Markdown Fast Preview → Preview`
   - Or use keyboard shortcut (if configured)
3. Preview window opens as non-modal dialog
4. Window can be moved to 2nd monitor or split between monitors
5. CudaText remains on top (window doesn't take focus)

## Keyboard Shortcuts

Default keybindings can be configured in:
- CudaText → Preferences → Menus → Markdown Fast Preview

## License

MIT License - see LICENSE file for details.

## Version History

See HISTORY.md for detailed change log.