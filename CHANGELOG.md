# Changelog

## Unreleased

### When you upgrade

After the steps below, build each of your outputs once with `-a`, because an upgrade alone changes no page.

- **The pictures get new file names, so every diagram is drawn again.** The address of the server is no longer part of
  a name. If you commit your pictures in `kroki_cache_dir`, first delete the old ones, which are the files there whose
  names are 64 letters and digits. Then build each of your outputs once with `-a` while your server can be reached, and
  commit the new pictures. Delete before you build, because the new names look like the old ones. Without `-a`, nothing
  is drawn for a page that hasn't changed. Until the new pictures are committed, a build without a network stops. Upgrade
  everywhere at the same time, also in CI, because 0.1.0 doesn't find the new pictures.

  The files that `render()` saves get new names too. If your program uses the path that `render()` returns, there is
  nothing to do. If you wrote a file name down somewhere, change it there.

### What else is new

- With `kroki_url = None`, or `-D kroki_url=` on the command line, the build
  [never asks a server](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/cache-and-offline-builds.md#never-asking-a-server).
  It uses the pictures it has, and if some are missing, it stops and names them together. `render()` takes `server=None`
  in the same way.
- A change of `kroki_url` no longer draws your diagrams again. To have a new server draw them,
  [delete the pictures and build with `-a`](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/cache-and-offline-builds.md#when-a-diagram-is-drawn-again).
- sphinxext-kroki now runs on Sphinx 8.2 or later, below 10, and on Python 3.11 or later. Before, it needed Sphinx 9.2 and Python 3.13.
- A Mermaid diagram with a link, such as `click A href "https://example.org"`, is now shown. The link can't be clicked
  on the page. Before, browsers showed a broken picture in its place.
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
