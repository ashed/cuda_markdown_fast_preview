[b]Markdown Fast Preview Plugin[/b]

Markdown preview in an additional window without calling browser. Uses native [b]md_view[/b] control renderer.

[b]PR and MR are welcome.[/b]

[b]Author[/b]
ashed (https://github.com/ashed/cuda_markdown_fast_preview)

[b]Features[/b]
[list]
[*][b]Native md_view renderer[/b] - No browser dependency. Markdown displayed using CudaText's built-in md_view control.
[*][b]Monitor placement flexibility[/b] - Window can be placed on 2nd monitor or split between monitors.
[*][b]Does not take focus[/b] - topmost=False setting allows CudaText to stay on top while preview renders.
[*][b]Non-modal window[/b] - Returns immediately, doesn't block CudaText operations.
[*][b]Never shows on taskbar[/b] - taskbar=2 configuration.
[/list]

[b]Preview Methods[/b]

[b]Main Preview Command[/b]
Markdown Fast Preview → Preview (Command palette or shortcut)
Preview entire current document

[b]Keyboard Shortcut[/b]
Configure your own shortcut in CudaText preferences

[b]Configuration[/b]

Settings located at: On Linux: /home/username/.config/cudatext/settings/ On Windows: %APPDATA%\CudaText\settings\

[b]Default Settings[/b]
[code]
Setting           Default    Description
---------------------------------------------------------------
dialog_topmost    false      Don't take focus - CudaText stays on top
dialog_taskbar    2          Never show on taskbar
md_view_font_windows Consolas Windows font
md_view_font_linux   DejaVu Sans Mono Linux font
md_view_font_macos   Menlo macOS font
[/code]

[b]OS-Specific Font Substitutions[/b]

The plugin supports different monospace fonts depending on the operating system:
[list]
[*][b]Windows[/b]: Consolas (default)
[*][b]Linux[/b]: DejaVu Sans Mono (default)
[*][b]macOS[/b]: Menlo (default)
[/list]
Users can customize these in their settings file.

[b]Installation[/b]

Copy plugin directory to CudaText plugins folder:
[list]
[*][b]Linux[/b]: /home/username/.config/cudatext/py/
[*][b]Windows[/b]: %APPDATA%\CudaText\py\
[/list]

Restart CudaText

The plugin is automatically loaded

[b]Usage[/b]
[list]
[*]Open a Markdown file (.md, .markdown, .mdown)
[*]Run command: Markdown Fast Preview → Preview
   Or use keyboard shortcut (if configured)
[*]Preview window opens as non-modal dialog
[/list]

[b]Keyboard Shortcuts[/b]

Default keybindings can be configured in:

CudaText → Preferences → Menus → Markdown Fast Preview

[url=https://github.com/ashed/cuda_markdown_fast_preview]https://github.com/ashed/cuda_markdown_fast_preview[/url]