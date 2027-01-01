# Options and settings

Options belong to one diagram and go into the page. Settings apply to all diagrams and go into `conf.py`.

## Options for one diagram

The options come right after the first line of the `kroki` directive. Then comes a blank line, and then the diagram's
text, which is called its source. This example also has a label in front, so that other pages can link to it:

````markdown
(docs-pipeline)=

```{kroki} mermaid
:alt: Docs with diagrams go through sphinx-build to an HTML site and a PDF manual.
:caption: From one source to a site and a manual
:width: 80%

%%{init: {"themeVariables": {"lineColor": "#888888"}}}%%
flowchart LR
  docs["Docs with diagrams"] --> build["sphinx-build"]
  build --> site["HTML site"]
  build --> manual["PDF manual"]
```
````

![Docs with diagrams go through sphinx-build to an HTML site and a PDF manual.](../images/docs-pipeline-18971bac6978.png)

You can use these options:

| Option | Value | Effect |
|---|---|---|
| `:file:` | a path, relative to the page, or to the source directory with a leading `/` | reads the diagram source from this file |
| `:alt:` | text | sets the image's alt text |
| `:caption:` | one line of inline markup | puts the image in a figure with this caption |
| `:width:` | a length, a percentage or a unitless number | sets the image's width |
| `:height:` | a length or a unitless number | sets the image's height |
| `:align:` | `left`, `center` or `right` | aligns the figure, or the image when there is no caption |
| `:class:` | class names | adds these classes to the image |

If you give a `:caption:` and no `:alt:`, the caption's text becomes the alt text.

## Keeping the source in a file

With `:file:`, the diagram source is in a file of its own, and the directive has nothing below its options. As with
Sphinx's `literalinclude`, the path can use `..` and symbolic links, so the file can live outside your source directory.
When the file changes, the next build draws the diagram again.

This is also how you use an Excalidraw drawing. Save it beside the page, for example as `shop.excalidraw`, write
`excalidraw` after `kroki`, and add `:file: shop.excalidraw`.

## Linking to a diagram

Put a label in front of the diagram. In Markdown it's `(docs-pipeline)=`, as above, and in reStructuredText
`.. _docs-pipeline:`. If the diagram has a caption and `conf.py` says `numfig = True`, `{numref}` in Markdown and
`:numref:` in reStructuredText link to it by its figure number.

## Mermaid on dark pages

Kroki draws Mermaid diagrams on a transparent background, so the usual dark arrows disappear when the page is dark. The
`%%{init}%%` line in the example makes them grey, which shows on both.

## Settings for all diagrams

| Setting | Default | Meaning |
|---|---|---|
| `kroki_url` | `"https://kroki.io"` | the address of [the Kroki server](your-own-server.md): `http` or `https`, a host, and an optional path prefix. With `None` or an empty string, [the build never asks a server](cache-and-offline-builds.md#never-asking-a-server) |
| `kroki_cache_dir` | `None` | the directory for [the cached images](cache-and-offline-builds.md), as a string or a `Path` |
| `kroki_html_fallback_formats` | `{}` | a second format for HTML pages, per diagram type, for [exporting them](formats-and-export.md#exporting-to-docx-odt-or-pdf) |

The time to wait for the server isn't a setting. Each connection attempt and each read waits at most 30 seconds. There's
no limit on the DNS lookup or on the request as a whole.

The build asks for at most 4 pictures at once. If the server is busy, fails, or gives no answer, the build tries once
more after 2 seconds. It waits longer when the server asks for that, but if the server asks for more than 30 seconds,
the build doesn't try again.

## When a diagram can't be drawn

The build stops when a directive has a mistake in it, and also when the server can't draw a diagram. The message names
the page and the line, and what the server said follows on the next lines. `sphinx-build` then exits with status 2,
whether or not you use `-W`. In a parallel build with `-j`, Sphinx may call it a parallel build error.

If the server refuses several diagrams, the build names them together before it stops, so you can correct them in one
go. In an HTML build, a diagram inside the directive of an extension, such as `todo` or `ifconfig`, is drawn later than
the others, so perhaps only the next build names it.

With `kroki_url = None`, the build also stops when a picture is missing. It names the missing pictures together in the
same way, and its last line says how to draw them.

The build asks for no more pictures and stops when the second try gets no answer either, or finds the server still
busy. It also stops when the server asks for too long a wait, or when a picture can't be saved.

A warning wouldn't be enough. Under `-W`, Sphinx would keep what it had already read, and the next build would pass
without the diagram.

If your own code runs Sphinx, the exception to catch is `sphinxext.kroki.errors.DiagramError`.
