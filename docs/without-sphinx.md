# Drawing diagrams without Sphinx

The function `render()` draws one diagram into a directory you choose. Sphinx is installed with the package, but
importing `render()` loads neither Sphinx nor docutils.

```python
from pathlib import Path

from sphinxext.kroki.render import render

path = render(
    "mermaid",
    "svg",
    "graph TD; A-->B",
    server="https://kroki.io",
    cache_dir=Path("_kroki"),
    timeout=30,
)
print(path)
```

`render()` returns the path of the picture, which this example prints. If the picture is already in the directory, the
server isn't asked again.

If the server is busy, fails, or gives no answer, `render()` tries once more after 2 seconds, or later if the server
asks for that. If the server asks to wait longer than the `timeout`, there is no second try. The `timeout` limits each
connection attempt and each read, not the whole call. So when a server doesn't answer, `render()` can take more than
twice the `timeout`.

The format is `svg`, `png`, `pdf` or `jpeg`, and anything else raises a `ValueError`.
[This table](formats-and-export.md#what-kroki-draws-for-each-diagram-type) shows which formats each type has.

Two more exceptions are in the same module:

- `RenderError` means that the server couldn't be reached, or that it answered with something other than the picture.
- `CacheWriteError` means that the picture couldn't be saved. It is a kind of `RenderError`.
