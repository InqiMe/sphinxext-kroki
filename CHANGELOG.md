# Changelog

## Unreleased

- sphinxext-kroki now runs on Sphinx 8.2 or later, below 10, and on Python 3.11 or later. Before, it needed Sphinx 9.2 and Python 3.13.

## 0.1.0 (2026-12-27)

This is the first release. sphinxext-kroki draws diagrams that you write as text in your Sphinx docs.

- The `kroki` directive takes the diagram type as its argument, and the diagram source inline or in `:file:`. Its
  other options are `:alt:`, `:caption:`, `:width:`, `:height:`, `:align:` and `:class:`.
- Each builder gets the first output format it accepts that Kroki offers for the diagram type.
- `kroki_url` sets the Kroki server, which is `https://kroki.io` by default.
- `kroki_html_fallback_formats` writes a `<picture>` with a PNG or JPEG fallback in HTML builders.
- `kroki_cache_dir` moves the cache to a directory of your choice, so images committed beside the pages build
  offline.
- `render()` draws a diagram from a Python program, without Sphinx.
- A diagram that has a mistake in it or can't be drawn stops the build, and the message names the page and line.
