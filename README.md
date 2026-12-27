# sphinxext-kroki

With sphinxext-kroki, you write a diagram as a few lines of text in your Sphinx docs, and your readers see a picture. To
change the picture, you change the text, and the next build draws it again.

[Kroki](https://kroki.io) does the drawing. It's a server that understands Mermaid, PlantUML, Graphviz, Excalidraw and
[many other types of diagrams](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/formats-and-export.md#what-kroki-draws-for-each-diagram-type).
You don't have to install a drawing program for any of them.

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

## Getting started

You need Python 3.11 or later and Sphinx 8.2 or later, below 10. Install the package, or add it to your project with
`uv add sphinxext-kroki` if you use uv:

```bash
pip install sphinxext-kroki
```

Then add it to `extensions` in your `conf.py`:

```python
extensions = ["myst_parser", "sphinxext.kroki"]
```

`myst_parser` is for pages in Markdown, and you install it separately, as
[myst-parser](https://pypi.org/project/myst-parser/). If all your pages are in reStructuredText, leave it out.

Now put a diagram into one of your pages. In Markdown, you can copy the one above. In reStructuredText, a small one
looks like this:

```rst
.. kroki:: graphviz
   :alt: Node a points to node b.

   digraph { a -> b }
```

![Node a points to node b.](https://raw.githubusercontent.com/InqiMe/sphinxext-kroki/main/images/quick-start-0e2fa974fba5.svg)

The word after `kroki` is the diagram type. `:alt:` describes the picture for people who can't see it, and every diagram
needs either that or a caption.

**Before you build:** the build sends the text of your diagrams to kroki.io, a free public server. If they hold anything
you wouldn't publish, [set up your own server](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/your-own-server.md)
first.

Then build your docs as usual, for example with `sphinx-build -M html docs docs/_build`. The first page is then in
`docs/_build/html/index.html`.

## What else it can do

- You can give a diagram a caption, a size and a figure number, or keep its text in a file of its own.
  [Options and settings](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/options-and-settings.md) shows how.
- On HTML pages the pictures are SVG. In a PDF made with LaTeX, they are PDF or PNG. You can also
  [export your docs to Word or LibreOffice](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/formats-and-export.md#exporting-to-docx-odt-or-pdf).
  Some types, such as Excalidraw, only come as SVG, and a LaTeX build stops at them.
- Each picture is drawn once and then kept. If you commit the pictures,
  [your docs build without a network](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/cache-and-offline-builds.md).
- If a diagram has a mistake in it, the build stops and tells you the page and the line, so no page goes out with a
  picture missing.
- You can also [draw a diagram from a Python program](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/without-sphinx.md),
  without Sphinx.

## If you already use another extension

There's an older package for Kroki, sphinxcontrib-kroki, and a newer fork of it, sphinx-kroki.
[How other extensions differ](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/other-kroki-extensions.md) says
what works better here, what only those two can do, and what you'd change in your pages.

If you use sphinxcontrib-mermaid, your Mermaid diagrams would become finished pictures. They go into a LaTeX PDF without
mermaid-cli, and you can commit them while the text stays in the page.
[This section](https://github.com/InqiMe/sphinxext-kroki/blob/main/docs/other-kroki-extensions.md#if-you-use-sphinxcontrib-mermaid)
also says what you'd lose.

## Contributing

If something is wrong or missing,
[there's a short form](https://github.com/InqiMe/sphinxext-kroki/issues/new/choose) for it.
[CONTRIBUTING.md](https://github.com/InqiMe/sphinxext-kroki/blob/main/CONTRIBUTING.md) explains how to run the tests and
send a change.

## Licence

The code is under the [MIT licence](https://github.com/InqiMe/sphinxext-kroki/blob/main/LICENSE).
