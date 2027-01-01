# Changelog

## 0.2.0 (2027-01-01)

A Mermaid diagram with a link no longer shows as a broken picture, up to four pictures are drawn at once, and a build
can do without a server altogether. sphinxext-kroki now also supports Sphinx 8.2 and later, and Python 3.11 and later.

### When you upgrade

The pictures get new file names, which no longer depend on the server's address. So every diagram is sent to the
server and drawn once more. That happens when Sphinx next writes the page that the diagram is on: after you've changed
the page, in a build with `-a`, or in a clean build, as many do in CI.

If you commit your pictures in `kroki_cache_dir`:

1. Install 0.2.0 on your computer, and don't push anything yet. Your CI needs the new version and the new pictures
   together, because 0.1.0 doesn't find them.
2. Delete the old pictures in that directory. Their names are 64 letters and digits with an ending such as `.svg`. Do it
   before you build, because the new names look the same. If you've already built, delete them all.
3. While your server can be reached, build each format that you publish once with `-a`, such as
   `sphinx-build -M html docs docs/_build -a` and the same with `latex`. Without `-a`, an HTML build draws nothing for a
   page that hasn't changed.
4. Commit the new pictures together with the new version in your requirements, and push. If one of the two is missing, a
   build without a network stops.

If you don't commit them, you don't have to do anything. To draw them all now, which also repairs Mermaid diagrams that
have a link, build each format once with `-a`.

If you draw diagrams from a Python program with `render()`, the files that it saves get new names too. If your program
uses the path that `render()` returns, there is nothing to do. If your code contains one of the file names, change it there.

### What is new

- A Mermaid diagram with a link, such as `click A href "https://example.org"`, is now shown. The link can't be clicked
  on the page. Before, browsers showed a broken picture in its place.
- sphinxext-kroki now runs on Sphinx 8.2 or later, below 10, and on Python 3.11 or later. Before, it needed Sphinx 9.2
  and Python 3.13.
- With `kroki_url = None`, or `-D kroki_url=` on the command line, the build
  [never asks a server](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/cache-and-offline-builds.md#never-asking-a-server).
  It uses the pictures it has, and if some are missing, it stops and lists them all. `render()` takes `server=None`
  in the same way.
- A build with several new pictures is faster, because up to four are drawn at once. How much you gain depends on the
  server.
- If the server is busy, fails, or doesn't answer, the build tries once more before it stops. `render()` does the same,
  so a call to it can take longer than before.
- If the server refuses several diagrams, the build lists them all. Before, it stopped at the first.
- When you change `kroki_url`, the build now goes on using the pictures it has. To have the new server draw them,
  [delete the pictures and build with `-a`](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/cache-and-offline-builds.md#when-a-diagram-is-drawn-again).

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
