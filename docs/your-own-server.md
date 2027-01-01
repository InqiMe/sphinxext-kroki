# Using your own Kroki server

Unless you change it, your diagrams are drawn by the public server at `https://kroki.io`. For every picture that isn't
in [the cache](cache-and-offline-builds.md) yet, the build sends the whole source of the diagram there. If you run a
server of your own, it goes only to that one. With `kroki_url = None`, the build
[never asks a server](cache-and-offline-builds.md#never-asking-a-server).

## Setting it up

You can run Kroki with Docker:

```bash
docker run -d -p 8000:8000 yuzutech/kroki
```

Then put its address into `conf.py`:

```python
kroki_url = "http://localhost:8000"
```

To use it for a single build only, pass `-D kroki_url=http://localhost:8000` to `sphinx-build` instead.

The pictures you already have stay in use, whichever server drew them. To have your own server draw them all again, see
[when a diagram is drawn again](cache-and-offline-builds.md#when-a-diagram-is-drawn-again).

This one container draws PlantUML, Graphviz and many other types. Mermaid, BPMN, Excalidraw and diagrams.net each need
another container beside it, and Kroki's [install guide](https://docs.kroki.io/kroki/setup/install/) says how to start
them.

Your own server gets up to 4 requests at once from a build, as kroki.io does, and there is no setting for that. How much
time it saves depends on how many pictures the server can draw at the same time.

## Which servers to trust

The server decides what is in each picture, and an SVG file can contain scripts. They don't run when the picture is
shown in a page. But when a reader opens the SVG file itself, they do run, with the same rights as a script of your
site. So only use a server that you trust. A new address doesn't replace the pictures you have, so if you stop trusting
a server, [have them all drawn again](cache-and-offline-builds.md#when-a-diagram-is-drawn-again).

If you can't be sure of it, let your web server send the header `Content-Security-Policy: script-src 'none'` for
everything in `_images/`. Don't send it for the whole site, because it would also stop Sphinx's search.

Sphinx makes a picture with a `:width:` or `:height:` a link to its file. `:class: no-scaled-link` removes the link, but
readers can still open the picture in a new tab, so this doesn't replace the header.
