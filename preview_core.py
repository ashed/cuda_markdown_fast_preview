"""Editor-independent rendering core for Markdown Fast Preview.

The module contains no CudaText API calls, so it can also be tested with a
normal Python interpreter. Provides basic markdown-to-HTML rendering
without browser dependency.
"""

from __future__ import annotations

import copy
import html
import os
import re
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import mimetypes

# Import Markdown (already bundled with CudaText)
import markdown  # noqa: E402

# Import Pygments for syntax highlighting (optional)
try:
    from pygments.formatters import get_formatter_by_name  # noqa: E402
    from pygments.lexers import get_lexer_by_name  # noqa: E402
    PYGMENTS_AVAILABLE = True
except ImportError:
    PYGMENTS_AVAILABLE = False


def _strip_frontmatter(text: str) -> Tuple[Dict[str, Any], str]:
    """Strip YAML frontmatter from markdown text."""
    if not text.startswith("---"):
        return {}, text
    match = re.search(
        r"^---\r?\n(?!\r?\n)(.*?)(?<=\n)(?:---|\.\.\.)\r?\n", text, re.S
    )
    if not match:
        return {}, text
    try:
        import yaml

        class OrderedSafeLoader(yaml.SafeLoader):
            pass

        def construct_mapping(loader, node):
            loader.flatten_mapping(node)
            return OrderedDict(loader.construct_pairs(node))

        OrderedSafeLoader.add_constructor(
            yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_mapping
        )
        values = yaml.load(match.group(1), Loader=OrderedSafeLoader)
        return (values if isinstance(values, dict) else {}), text[match.end():]
    except Exception:
        return {}, text


def _render_markdown(
    text: str,
    parser: str = "markdown",
    enable_mathjax: bool = True,
    enable_pygments: bool = False,
    pygments_style: str = "github_dynamic",
    enable_tables: bool = True,
    enable_footnotes: bool = True,
    enable_fenced_code: bool = True,
    enable_task_lists: bool = True,
    enable_mermaid: bool = True,
    enable_codehilite: bool = True,
    enable_toc: bool = False,
    enable_abbr: bool = True,
) -> str:
    """Render markdown text to HTML body fragment.

    Args:
        text: Markdown text to render
        parser: Markdown parser name ("markdown", "github", "gitlab")
        enable_mathjax: Whether to include MathJax for LaTeX math
        enable_pygments: Whether to include Pygments syntax highlighting
        pygments_style: Pygments CSS style name
        enable_tables: Whether to enable tables extension
        enable_footnotes: Whether to enable footnotes extension
        enable_fenced_code: Whether to enable fenced code blocks
        enable_task_lists: Whether to enable task lists extension
        enable_mermaid: Whether to enable mermaid diagrams extension

    Returns:
        HTML body string (without <html>/<head> wrapper)
    """
    # Strip YAML frontmatter if present
    frontmatter, text = _strip_frontmatter(text)

    # Parse with Python-Markdown
    extensions: List[str] = []
    configs: Dict[str, Dict[str, Any]] = {}

    # MathJax/LaTeX support
    math_enabled = enable_mathjax
    if math_enabled:
        extensions.append("pymdownx.arithmatex")
        configs["pymdownx.arithmatex"] = {"generic": True}

    # Commonmark / GitHub Flavored Markdown extensions
    if enable_tables:
        extensions.append("tables")
    if enable_footnotes:
        extensions.append("footnotes")
    if enable_fenced_code:
        extensions.append("fenced_code")
    # 'cuddled_code_blocks' is not a standard extension; using fenced_code instead

    # Task lists: noted that md_view control natively supports CommonMark task lists
    # (via - [x] syntax). Python-Markdown doesn't have a universal tasklist extension,
    # but the setting is kept for configuration purposes.
    if enable_task_lists:
        # No extension added - md_view handles task lists natively
        pass

    # Mermaid diagrams extension (if enabled, note: this adds JS dependency)
    if enable_mermaid:
        extensions.append("pymdownx.superfences")
        configs["pymdownx.superfences"] = {
            "custom_fences": [
                {
                    "name": "mermaid",
                    "class": "mermaid",
                    "format": lambda info, content, options: f'<div class="mermaid">{content}</div>',
                }
            ]
        }

    # Additional extensions
    if enable_codehilite:
        extensions.append("codehilite")
    if enable_toc:
        extensions.append("toc")
    if enable_abbr:
        extensions.append("abbr")

    try:
        converter = markdown.Markdown(extensions=extensions, extension_configs=configs)
        result = converter.convert(text)
    except Exception as e:
        raise RuntimeError("Python-Markdown conversion failed: {}".format(e)) from e

    # Post-process: simple path handling for images
    # For fast preview, keep URLs as-is but ensure they work in file:// context
    result = _fix_image_urls(result)

    # Inject Pygments CSS if enabled and available
    if enable_pygments and PYGMENTS_AVAILABLE and pygments_style:
        try:
            formatter = get_formatter_by_name("html", style=pygments_style)
            head_css = formatter.get_style_defs(".highlight")
            # Inject CSS at the start of <body>
            result = result.replace(
                "<body>",
                '<style type="text/css">\n' + head_css + "\n</style>\n<body>",
                1,
            )
        except Exception:
            pass

    return result


def _fix_image_urls(source: str) -> str:
    """Fix image URLs for file:// protocol in fast preview.

    Converts relative paths to file:// URLs for local images.
    """
    pattern = re.compile(
        r'(?P<attr>\b(?:src)\s*=\s*)(?P<quote>["\'])(?P<url>.*?)(?P=quote)',
        re.I | re.S,
    )

    def replace(match: re.Match) -> str:
        attr = match.group("attr")
        url = match.group("url")
        quote = match.group("quote")

        # Skip if URL already has a protocol or is a fragment/id
        if url.startswith(("#", "data:", "mailto:", "javascript:", "http:", "https:")):
            return match.group(0)

        # For local file paths, convert to file:// URL
        # If it's a relative path without protocol, prepend file://
        if not url.startswith(("http", "https", "data:", "mailto:", "javascript:")):
            # Relative path - convert to file:// URL
            if url.startswith("/"):
                new_url = "file://" + url
            else:
                new_url = "file:///" + url.replace(os.sep, "/")
            return "{}{}{}".format(attr, quote, new_url, quote)

        return match.group(0)

    return pattern.sub(replace, source)


def _document(
    body: str,
    fallback_title: str = "untitled",
    compiler: str = "markdown",
    settings: Optional[Dict[str, Any]] = None,
) -> str:
    """Build a complete HTML document from the body fragment.

    Returns full HTML string with <html><head><body> structure.
    """
    # Head content
    head_parts = []

    # Charset
    head_parts.append('<meta charset="utf-8">')

    # Viewport
    head_parts.append(
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
    )

    # MathJax if enabled
    if settings and settings.get("enable_mathjax", True):
        head_parts.append('<script src="js/mathjax4_config.js"></script>')
        head_parts.append('<script src="js/tex-mml-chtml.js"></script>')
        # Mermaid if configured
        head_parts.append('<script src="js/mermaid.min.js"></script>')
        head_parts.append('<script src="js/mermaid_config.js"></script>')

    # Pygments CSS if available
    if settings and settings.get("pygments_inject_css", True):
        if PYGMENTS_AVAILABLE:
            pygments_style = settings.get("pygments_style", "github_dynamic")
            if pygments_style:
                try:
                    formatter = get_formatter_by_name("html", style=pygments_style)
                    head_parts.append(
                        '<style type="text/css">\n'
                        + formatter.get_style_defs(".highlight")
                        + "\n</style>"
                    )
                except Exception:
                    pass

    head = "\n".join(head_parts)

    title = fallback_title
    if settings and isinstance(settings.get("meta"), dict):
        title = settings["meta"].get("title", fallback_title) or fallback_title

    head += "\n<title>{}</title>".format(html.escape(str(title)))

    full_html = (
        "<!DOCTYPE html>"
        "<html>"
        "<head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">{}</head>"
        "<body data-theme=\"auto\"><article class=\"markdown-body\">{}</article></body>"
        "</html>"
    ).format(head, body)

    return full_html


# Convenience function: render markdown to full HTML document
def render(
    text: str,
    enable_mathjax: bool = True,
    enable_pygments: bool = False,
    pygments_style: str = "github_dynamic",
    title: str = "Markdown Preview",
) -> Tuple[str, str]:
    """Render markdown text to HTML.

    Returns:
        Tuple of (full_html_document, body_fragment)
    """
    body = _render_markdown(
        text,
        parser="markdown",
        enable_mathjax=enable_mathjax,
        enable_pygments=enable_pygments,
        pygments_style=pygments_style,
    )
    full_html = _document(body, fallback_title=title)
    return full_html, body
