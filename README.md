# sphinxext-kroki

[PyPI](https://pypi.org/project/sphinxext-kroki/) |
[Documentation](https://github.com/InqiMe/sphinxext-kroki/tree/main/docs) |
[Changelog](https://github.com/InqiMe/sphinxext-kroki/blob/main/CHANGELOG.md)

With sphinxext-kroki, the diagrams that you write as text in Mermaid, PlantUML or Graphviz become pictures in your Sphinx
docs, on the website and in the PDF. Your build sends the text to a server that runs a program called
[Kroki](https://kroki.io) and draws the pictures: the public kroki.io, or your own, which you can start with Docker. So
you don't have to install Node.js or Java.

For example, you write this in a Markdown page:

````markdown
```{kroki} plantuml
:alt: A customer orders a book, and the shop asks its warehouse for it.

@startuml
Customer -> Shop: orders a book
Shop -> Warehouse: asks for it
Warehouse --> Shop: two left
Shop --> Customer: arrives tomorrow
@enduml
```
````

And your readers see this:

![A customer orders a book, and the shop asks its warehouse for it.](https://raw.githubusercontent.com/InqiMe/sphinxext-kroki/main/images/shop-order-b93fc6b0edc7.svg)

To change the picture, you change the text, and the next build draws it again. Because it's a picture, visitors to your
website can't search or select the words in it, and a link inside a diagram can't be clicked.

If you use sphinxcontrib-mermaid now, read
[what you'd gain and what you'd lose](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/other-kroki-extensions.md#if-you-use-sphinxcontrib-mermaid).

## Getting started

You need Python 3.11 or later and Sphinx 8.2 or later, below 10. Install the package into the same environment as Sphinx:

```bash
pip install sphinxext-kroki  # or, if you use uv: uv add sphinxext-kroki
```

Then add it to the list of extensions in your `conf.py`, where its name has a dot:

```python
extensions = [
    # Keep what is already here.
    "sphinxext.kroki",
]
```

Pages in Markdown also need `"myst_parser"` in that list, from the package
[myst-parser](https://pypi.org/project/myst-parser/), which you get with `pip install myst-parser`.

Now put a diagram into one of your pages. In Markdown, you can copy the one above. In reStructuredText, a small one
looks like this:

```rst
.. kroki:: plantuml
   :alt: A sends B a message.

   @startuml
   A -> B
   @enduml
```

The word after `kroki` is the diagram type. `:alt:` describes the picture for people who can't see it, and every diagram
needs either that or a caption.

**Before you build:** unless you set `kroki_url` to your own server, the build sends the text of your diagrams to
kroki.io, a free public server. So if they hold anything you wouldn't publish, first
[set up your own server](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/your-own-server.md) and put its address
into `conf.py`, for example:

```python
kroki_url = "http://localhost:8000"
```

Then build your docs as usual, for example with `sphinx-build -M html docs docs/_build`, where `docs` is the folder with
your `conf.py`, and open `docs/_build/html/index.html`.

## What else it can do

- Kroki also draws Excalidraw and
  [many other types of diagrams](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/formats-and-export.md#what-kroki-draws-for-each-diagram-type).
- You can keep a diagram's text in a file of its own. In the page, you then write `:file: order.puml`, for example, in
  place of the text. [Options and settings](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/options-and-settings.md)
  also shows captions, sizes and figure numbers.
- Mermaid, PlantUML and Graphviz work in HTML and in a PDF made with LaTeX. Some other types, such as Excalidraw, only
  come as SVG, and a LaTeX build stops at them. With pandoc, a separate program, you can also
  [export your docs to Word or LibreOffice](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/formats-and-export.md#exporting-to-docx-odt-or-pdf).
- Each picture is drawn once and then kept in the build folder. If you set `kroki_cache_dir` and commit the pictures
  there, the build takes them from that folder and only asks the server for new ones. With `kroki_url = None`, it
  [never asks a server](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/cache-and-offline-builds.md).
- If the server refuses a diagram, for example because of a mistake in its text, the build stops and tells you the page
  and the line. If the server gives no answer, the build tries once more before it stops.
- You can also [draw a diagram from a Python program](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/without-sphinx.md),
  without Sphinx.

## If you already use another extension

With sphinxcontrib-mermaid, your readers' browsers draw the diagrams by default. With sphinxext-kroki, they are drawn
when you build your docs:

- Your HTML pages show finished pictures, which need no JavaScript.
- A PDF made with LaTeX gets them without mermaid-cli.
- You can commit the pictures, and the Mermaid text stays in your source files.

You'd write `{kroki} mermaid` in place of `{mermaid}`, and give every diagram an `:alt:` or a `:caption:`, because the
build stops without one.

For Kroki, there's an older package, sphinxcontrib-kroki, and a newer fork of it, sphinx-kroki.
[How other extensions differ](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/other-kroki-extensions.md) says
what this one does differently, what only those two can do, and what you'd change in your pages.

## Contributing

If something is wrong or missing,
[there's a short form](https://github.com/InqiMe/sphinxext-kroki/issues/new/choose) for it.
[CONTRIBUTING.md](https://github.com/InqiMe/sphinxext-kroki/blob/main/CONTRIBUTING.md) explains how to run the tests and
send a change.

## Licence

The code is under the [MIT licence](https://github.com/InqiMe/sphinxext-kroki/blob/main/LICENSE).
