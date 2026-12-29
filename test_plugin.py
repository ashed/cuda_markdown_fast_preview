"""Unit tests for Markdown Fast Preview plugin - preview_core only.

The preview_core module has NO CudaText API dependencies, so it can run
standalone with just Python and the 'markdown' package imported.
This test file can be run outside CudaText.
"""
import sys
import os

# Add plugin directory to path for preview_core import
sys.path.insert(0, os.path.dirname(__file__))

from preview_core import (
    _strip_frontmatter,
    _render_markdown,
    _fix_image_urls,
    _document,
    render,
)


# Mock CudaText constants and functions for standalone testing
# These are needed only if tests reference CudaText API functions
DBORDER_SIZE = 1
ALIGN_CLIENT = "client"


def test_strip_frontmatter_no_frontmatter():
    """Test stripping frontmatter from text without frontmatter."""
    frontmatter, text = _strip_frontmatter("Just plain text no frontmatter")
    assert frontmatter == {}
    assert text == "Just plain text no frontmatter"


def test_strip_frontmatter_with_frontmatter():
    """Test stripping frontmatter from text with YAML frontmatter."""
    text = """---
title: Test
tags: [markdown]
---

# Heading

Some content."""
    frontmatter, remaining = _strip_frontmatter(text)
    assert frontmatter.get("title") == "Test"
    assert frontmatter.get("tags") == ["markdown"]
    assert "# Heading" in remaining
    assert "Some content." in remaining


def test_strip_frontmatter_multidot():
    """Test stripping frontmatter with multi-dot delimiter."""
    text = "---.\ntitle: Test\n---\n# Heading\nContent ..."
    frontmatter, remaining = _strip_frontmatter(text)
    assert frontmatter.get("title") == "Test"
    assert "# Heading" in remaining


def test_render_basic_markdown():
    """Test basic markdown rendering to HTML."""
    text = "# Heading\n\nSome **bold** text and *italic*."
    html_body = _render_markdown(text)
    assert "<h1>" in html_body
    assert "bold" in html_body.lower()
    assert "italic" in html_body.lower()


def test_render_with_mathjax():
    """Test markdown rendering with MathJax/LaTeX support."""
    text = "$$E = mc^2$$"
    html_body = _render_markdown(text, enable_mathjax=True)
    assert "arithmatex" in html_body or "MathJax" in html_body


def test_render_without_mathjax():
    """Test markdown rendering without MathJax."""
    text = "$$E = mc^2$$"
    html_body = _render_markdown(text, enable_mathjax=False)
    assert "mathjax" not in html_body.lower()


def test_render_with_pygments_disabled():
    """Test markdown rendering with Pygments syntax highlighting disabled."""
    text = "```python\nprint('hello')\n```"
    html_body = _render_markdown(text, enable_pygments=False)
    assert "pygments" not in html_body.lower()


def test_fix_image_urls_relative_path():
    """Test fixing relative image URLs to file:// protocol."""
    html = '<img src="images/logo.png" alt="logo"/>'
    fixed = _fix_image_urls(html)
    assert "file:///" in fixed


def test_fix_image_urls_absolute_skip():
    """Test that absolute URLs are skipped (not modified)."""
    html = '<img src="https://example.com/image.png" alt="image"/>'
    fixed = _fix_image_urls(html)
    assert fixed == html


def test_fix_image_urls_data_skip():
    """Test that data: URLs are skipped (not modified)."""
    html = '<img src="data:image/png;base64,abc123" alt="image"/>'
    fixed = _fix_image_urls(html)
    assert fixed == html


def test_fix_image_urls_http_skip():
    """Test that http: URLs are skipped (not modified)."""
    html = '<img src="http://example.com/image.png" alt="image"/>'
    fixed = _fix_image_urls(html)
    assert fixed == html


def test_fix_image_urls_fragment_skip():
    """Test that fragment URLs are skipped (not modified)."""
    html = '<img src="#section1" alt="section"/>'
    fixed = _fix_image_urls(html)
    assert fixed == html


def test_document_basic():
    """Test building a complete HTML document from body fragment."""
    body = "<p>Hello World</p>"
    html = _document(body, fallback_title="Test Title")
    # Check for body tag (with or without attributes) and title
    assert "data-theme" in html or "<body" in html
    assert "Test Title" in html


def test_document_with_settings():
    """Test building HTML document with settings dict."""
    body = "<p>Test content</p>"
    settings = {
        "enable_mathjax": True,
        "pygments_style": "github_dark",
        "meta": {"title": "Custom Title"},
    }
    html = _document(body, settings=settings)
    assert "Custom Title" in html


def test_render_function_returns_tuple():
    """Test that render() returns a (full_html, body) tuple."""
    text = "# Test\n\nSome content."
    full_html, body = render(text)
    assert isinstance(full_html, str)
    assert isinstance(body, str)
    assert body in full_html


def test_complex_markdown():
    """Test rendering complex markdown with various features."""
    text = "# Document Title\n\nSome **bold** and *italic* text.\n\n1. First item\n2. Second item\n\n[Link text](https://example.com)\n\n| Table | Column |\n|-------|--------|\n| Row 1 | Data   |\n\n```python\ndef hello():\n    print('Hello, World!')\n```"
    html_body = _render_markdown(text, enable_mathjax=False, enable_pygments=False)
    assert "<h1>" in html_body
    assert "bold" in html_body.lower()
    assert "item" in html_body.lower()
    assert "link" in html_body.lower() or "href" in html_body.lower()
    assert "code" in html_body.lower()


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])