# Changelog

## Unreleased

- sphinxext-kroki now runs on Sphinx 8.2 or later, below 10, and on Python 3.11 or later. Before, it needed Sphinx 9.2 and Python 3.13.
- A Mermaid diagram with a link, such as `click A href "https://example.org"`, is now shown. The link can't be clicked
  on the page. Before, browsers showed a broken picture in its place. **If you have such a diagram, delete the cache
  once, and then build each of your HTML and EPUB outputs with `-a`.** Otherwise the broken picture would be used again.
  [The cache, and building offline](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/cache-and-offline-builds.md)
  says where the cache is. If you commit your pictures in `kroki_cache_dir`, delete only the `.svg` files that
  sphinxext-kroki saved there, whose names are 64 letters and digits. Then build in the same way, and commit the new
  ones.
- A build with several new pictures is faster, because up to four are drawn at once. How much you gain depends on the
  server.
- If the server is busy, fails, or doesn't answer, the build tries once more before it stops. `render()` does the same,
  so a call to it can take longer than before.
- When the server refuses several diagrams, the build names them together and not only the first.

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
