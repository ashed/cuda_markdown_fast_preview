"""Run preview_core tests directly with python3."""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from preview_core import (
    _strip_frontmatter,
    _render_markdown,
    _fix_image_urls,
    _document,
    render,
)

errors = []

# Test 1: strip frontmatter no frontmatter
try:
    frontmatter, text = _strip_frontmatter("Just plain text\nno frontmatter")
    assert frontmatter == {}, f"Expected {{}}, got {frontmatter}"
    assert text == "Just plain text\nno frontmatter", f"Unexpected text: {text}"
    print("PASS: test_strip_frontmatter_no_frontmatter")
except AssertionError as e:
    print(f"FAIL: test_strip_frontmatter_no_frontmatter: {e}")
    errors.append(1)

# Test 2: strip frontmatter with frontmatter
try:
    text = """---
title: Test
tags: [markdown]
---

# Heading

Some content."""
    frontmatter, remaining = _strip_frontmatter(text)
    assert frontmatter.get("title") == "Test", f"title mismatch: {frontmatter}"
    assert frontmatter.get("tags") == ["markdown"], f"tags mismatch: {frontmatter}"
    assert "# Heading" in remaining, "Heading not in remaining"
    assert "Some content." in remaining, "Content not in remaining"
    print("PASS: test_strip_frontmatter_with_frontmatter")
except AssertionError as e:
    print(f"FAIL: test_strip_frontmatter_with_frontmatter: {e}")
    errors.append(2)

# Test 3: strip frontmatter multidot
try:
    text = """---
title: Test
---

# Heading
Content ..."""
    frontmatter, remaining = _strip_frontmatter(text)
    assert frontmatter.get("title") == "Test"
    assert "# Heading" in remaining
    print("PASS: test_strip_frontmatter_multidot")
except AssertionError as e:
    print(f"FAIL: test_strip_frontmatter_multidot: {e}")
    errors.append(3)

# Test 4: basic markdown rendering
try:
    text = "# Heading\n\nSome **bold** text and *italic*."
    html_body = _render_markdown(text)
    assert "<h1>" in html_body, f"<h1> not in {html_body}"
    assert "bold" in html_body.lower(), "bold not in rendered"
    assert "italic" in html_body.lower(), "italic not in rendered"
    print("PASS: test_render_basic_markdown")
except AssertionError as e:
    print(f"FAIL: test_render_basic_markdown: {e}")
    errors.append(4)

# Test 5: mathjax enabled
try:
    text = "$$E = mc^2$$"
    html_body = _render_markdown(text, enable_mathjax=True)
    assert "arithmatex" in html_body or "MathJax" in html_body, f"MathJax not found in {html_body}"
    print("PASS: test_render_with_mathjax")
except AssertionError as e:
    print(f"FAIL: test_render_with_mathjax: {e}")
    errors.append(5)

# Test 6: mathjax disabled
try:
    text = "$$E = mc^2$$"
    html_body = _render_markdown(text, enable_mathjax=False)
    assert "mathjax" not in html_body.lower(), f"mathjax found in {html_body}"
    print("PASS: test_render_without_mathjax")
except AssertionError as e:
    print(f"FAIL: test_render_without_mathjax: {e}")
    errors.append(6)

# Test 7: pygments enabled
try:
    text = "```python\nprint('hello')\n```"
    html_body = _render_markdown(text, enable_pygments=True, pygments_style="github_dynamic")
    assert "highlight" in html_body.lower() or "github_dynamic" in html_body, f"Pygments not found in {html_body}"
    print("PASS: test_render_with_pygments")
except AssertionError as e:
    print(f"FAIL: test_render_with_pygments: {e}")
    errors.append(7)

# Test 8: pygments disabled
try:
    text = "```python\nprint('hello')\n```"
    html_body = _render_markdown(text, enable_pygments=False)
    assert "pygments" not in html_body.lower(), f"pygments found in {html_body}"
    print("PASS: test_render_with_pygments_disabled")
except AssertionError as e:
    print(f"FAIL: test_render_with_pygments_disabled: {e}")
    errors.append(8)

# Test 9: fix image URLs relative path
try:
    html = '<img src="images/logo.png" alt="logo"/>'
    fixed = _fix_image_urls(html)
    assert "file:///" in fixed, f"file:/// not in {fixed}"
    print("PASS: test_fix_image_urls_relative_path")
except AssertionError as e:
    print(f"FAIL: test_fix_image_urls_relative_path: {e}")
    errors.append(9)

# Test 10: absolute URLs skip
try:
    html = '<img src="https://example.com/image.png" alt="image"/>'
    fixed = _fix_image_urls(html)
    assert fixed == html, f"Absolute URL was modified: {fixed}"
    print("PASS: test_fix_image_urls_absolute_skip")
except AssertionError as e:
    print(f"FAIL: test_fix_image_urls_absolute_skip: {e}")
    errors.append(10)

# Test 11: data: URLs skip
try:
    html = '<img src="data:image/png;base64,abc123" alt="image"/>'
    fixed = _fix_image_urls(html)
    assert fixed == html, f"data: URL was modified: {fixed}"
    print("PASS: test_fix_image_urls_data_skip")
except AssertionError as e:
    print(f"FAIL: test_fix_image_urls_data_skip: {e}")
    errors.append(11)

# Test 12: http: URLs skip
try:
    html = '<img src="http://example.com/image.png" alt="image"/>'
    fixed = _fix_image_urls(html)
    assert fixed == html, f"http: URL was modified: {fixed}"
    print("PASS: test_fix_image_urls_http_skip")
except AssertionError as e:
    print(f"FAIL: test_fix_image_urls_http_skip: {e}")
    errors.append(12)

# Test 13: fragment URLs skip
try:
    html = '<img src="#section1" alt="section"/>'
    fixed = _fix_image_urls(html)
    assert fixed == html, f"Fragment URL was modified: {fixed}"
    print("PASS: test_fix_image_urls_fragment_skip")
except AssertionError as e:
    print(f"FAIL: test_fix_image_urls_fragment_skip: {e}")
    errors.append(13)

# Test 14: document basic
try:
    body = "<p>Hello World</p>"
    html = _document(body, fallback_title="Test Title")
    # Body may have data-theme attribute (e.g. <body data-theme="auto">)
    assert "<!DOCTYPE html>" in html, f"DOCTYPE not in {html}"
    assert "<html>" in html, f"<html> not in {html}"
    assert "<head>" in html, f"<head> not in {html}"
    assert "data-theme" in html or "<body" in html, f"<body> not in {html}"
    assert "Hello World" in html, f"Hello World not in {html}"
    print("PASS: test_document_basic")
except AssertionError as e:
    print(f"FAIL: test_document_basic: {e}")
    errors.append(14)

# Test 15: document with settings
try:
    body = "<p>Test content</p>"
    settings = {
        "enable_mathjax": True,
        "pygments_style": "github_dark",
        "meta": {"title": "Custom Title"},
    }
    html = _document(body, settings=settings)
    assert "Custom Title" in html, f"Custom Title not in {html}"
    print("PASS: test_document_with_settings")
except AssertionError as e:
    print(f"FAIL: test_document_with_settings: {e}")
    errors.append(15)

# Test 16: render function returns tuple
try:
    text = "# Test\n\nSome content."
    full_html, body = render(text)
    assert isinstance(full_html, str), f"full_html not str: {type(full_html)}"
    assert isinstance(body, str), f"body not str: {type(body)}"
    assert body in full_html, f"body not in full_html"
    print("PASS: test_render_function_returns_tuple")
except AssertionError as e:
    print(f"FAIL: test_render_function_returns_tuple: {e}")
    errors.append(16)

# Test 17: complex markdown
try:
    text = """# Document Title

Some **bold** and *italic* text.

1. First item
2. Second item

[Link text](https://example.com)

| Table | Column |
|-------|--------|
| Row 1 | Data   |

```python
def hello():
    print("Hello, World!")
```
"""
    html_body = _render_markdown(text, enable_mathjax=False, enable_pygments=False)
    assert "<h1>" in html_body, f"<h1> not in {html_body}"
    assert "bold" in html_body.lower(), "bold not in rendered"
    assert "item" in html_body.lower(), "item not in rendered"
    assert "link" in html_body.lower() or "href" in html_body.lower(), "link not in rendered"
    assert "code" in html_body.lower(), "code not in rendered"
    print("PASS: test_complex_markdown")
except AssertionError as e:
    print(f"FAIL: test_complex_markdown: {e}")
    errors.append(17)

print()
if errors:
    print(f"{len(errors)} test(s) FAILED: {errors}")
    sys.exit(1)
else:
    print("All 17 tests PASSED!")
