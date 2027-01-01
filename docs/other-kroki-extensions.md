# How other extensions differ

Three packages draw Kroki diagrams in Sphinx. [sphinxcontrib-kroki](https://pypi.org/project/sphinxcontrib-kroki/) is
the oldest, and its last release, 1.3.0, is from November 2021. [sphinx-kroki](https://pypi.org/project/sphinx-kroki/)
is a fork of it from 2026, compared here in version 0.3.0. The third is this one, sphinxext-kroki.

sphinxcontrib-mermaid works without Kroki and has [a section of its own](#if-you-use-sphinxcontrib-mermaid) below.

## Which one to use

Keep the one you have if you need one of these things, which sphinxext-kroki can't do:

- They run on older versions. sphinxcontrib-kroki needs Python 3.6 or later and names no version of Sphinx, and
  sphinx-kroki needs Python 3.11 or later and Sphinx 7.4 or later. sphinxext-kroki needs the same Python as
  sphinx-kroki, but [a newer Sphinx](../README.md#getting-started).
- You can choose the format yourself, with `:format:` or `kroki_output_format`.
- You can pass Kroki's diagram options as YAML in `:options:`.
- They can tell the diagram type from a file's extension.
- If you translate your docs, they can use a translated diagram file for each language.
- sphinx-kroki can give a diagram type its own directive, such as `.. uml::`, and with MyST it can draw plain `mermaid`
  code blocks, which GitHub shows as diagrams too.
- sphinx-kroki accepts every type that your server knows, also one that Kroki adds later. sphinxext-kroki only accepts
  [the types in this table](formats-and-export.md#what-kroki-draws-for-each-diagram-type).

sphinxext-kroki does these things differently:

- The builder decides the format, so the same `conf.py` works for HTML and for LaTeX.
- A diagram that can't be drawn always stops the build. In the other two, a missing file is a warning, so the page is
  built without the diagram, and the build only fails if you use `-W`. In sphinx-kroki, the same goes for a diagram that
  the server refuses.
- You write the alt text. The other two use the whole diagram source as alt text, so that is what a screen reader gets.

sphinxcontrib-kroki also has four problems that neither sphinx-kroki nor sphinxext-kroki has:

- It imports `pkg_resources`, which setuptools no longer contains since version 82.0.0.
- On Sphinx 9.2, a diagram that the server refuses ends the build with a `SkipNode` traceback.
- A download that gets cut off stays in its cache as a broken picture.
- It waits for the server without a time limit.

## Changing your pages

Install sphinxext-kroki as [Getting started](../README.md#getting-started) shows. In `conf.py`, put `"sphinxext.kroki"`
in place of `"sphinxcontrib.kroki"` or `"sphinx_kroki"`. `kroki_url` stays as it is, and so do `:caption:`, `:align:`
and `:class:`. The rest is in the pages:

| In your pages now | With sphinxext-kroki |
|---|---|
| no alt text | `:alt:` or `:caption:` for every diagram |
| a file's name after `kroki`, or in `:filename:` | the diagram type after `kroki`, and the file's name in `:file:` |
| `:type:` | the diagram type after `kroki` |
| a short name for a type, such as `er` or `puml` | Kroki's own name, such as `erd` or `plantuml` |
| a directive for one type, such as `.. uml::`, or a plain `mermaid` code block | the `kroki` directive, such as `.. kroki:: plantuml` |
| `:name:` | [a label](options-and-settings.md#linking-to-a-diagram) in front of the diagram |
| `:format:`, or a format after `kroki` | nothing |
| `:options:` | nothing, so set them in the diagram source where the diagram type allows it |

The build stops at the first diagram that still has one of these old forms and names its page and line, so you can go
from one to the next until it passes. Only directives for one type and plain code blocks don't stop it. Search your
pages for those first, because Sphinx leaves the diagram out and at most reports an unknown directive.

You can delete `kroki_output_format`, `kroki_directives` and `kroki_type_aliases` from `conf.py`, since they no longer do
anything. If your CSS uses the classes `kroki` or `kroki-mermaid`, add them to your diagrams with `:class:`.

## If you use sphinxcontrib-mermaid

By default, [sphinxcontrib-mermaid](https://pypi.org/project/sphinxcontrib-mermaid/) puts the text of a diagram into the
HTML page, and the reader's browser draws it. For a PDF made with LaTeX, it uses the program mermaid-cli, which you
install yourself. This is how its version 2.1.1 works.

With sphinxext-kroki, you gain this:

- HTML pages contain finished pictures. They need no JavaScript, and your readers' browsers don't have to load Mermaid
  from another server.
- The PDF gets its pictures without mermaid-cli.
- You can commit the pictures and still keep the Mermaid text in your source files, as
  [Building offline](cache-and-offline-builds.md#building-offline) shows. sphinxcontrib-mermaid saves its pictures only
  in the build's output.
- A mistake in a diagram stops the build. When the browser does the drawing, you only see it in the finished page.

And you lose this:

- The text of each diagram goes to the Kroki server, which is the public one unless you
  [run your own](your-own-server.md). sphinxcontrib-mermaid doesn't send it anywhere.
- Readers can't zoom into a diagram or open it in full screen, and its colours don't change with a dark page.
- Readers can no longer search the page for the words in a diagram, or select and copy them, because it is a picture.
- In the PDF, a Mermaid diagram is a PNG. mermaid-cli makes a PDF of it, which can stay sharp at any size.
- There is no `autoclasstree`, which draws the inheritance of your Python classes.
- Settings such as `mermaid_config` in `conf.py` no longer do anything, and nothing warns you. Put a theme into the
  source of each diagram.
- Links that you set with `click` can't be clicked.
- sphinxcontrib-mermaid runs on Python 3.10 or later, and names no version of Sphinx.

In your pages, `.. mermaid::` becomes `.. kroki:: mermaid`, and in Markdown, `{mermaid}` becomes `{kroki} mermaid`. Put a
file's name into `:file:`, and give every diagram an `:alt:` or a `:caption:`. `:name:` becomes a label, as in the table
above, and `:zoom:` goes away. A `:title:` or `:config:` can go to the top of the diagram source, as `title:` or
`config:` between two lines of `---`.

Both packages can be in `extensions` at the same time, so you can change one diagram after the other. Take out
`"sphinxcontrib.mermaid"` only when no `.. mermaid::`, no `{mermaid}` and no `mermaid` code block that
`myst_fence_as_directive` turns into one is left, because the build doesn't stop at a directive that Sphinx doesn't know.
