# Picture formats and export

You don't choose a format for a diagram. Every Sphinx builder has a list of the formats it accepts, with its favourite
first, and each diagram gets the first one on that list that Kroki can draw. So the HTML build and the LaTeX build can
ask for the same PlantUML diagram in different formats:

````markdown
```{kroki} plantuml
:alt: The HTML build asks the Kroki server for SVG, and the LaTeX build asks it for PDF.

@startuml
"HTML build" -> "Kroki server": diagram source, as SVG
"Kroki server" --> "HTML build": SVG
"LaTeX build" -> "Kroki server": diagram source, as PDF
"Kroki server" --> "LaTeX build": PDF
@enduml
```
````

![The HTML build asks the Kroki server for SVG, and the LaTeX build asks it for PDF.](../images/builder-formats-c0c4f53acdd1.svg)

## What each builder gets

For three common diagram types, it works out like this:

| Builder | Mermaid | PlantUML | Excalidraw |
|---|---|---|---|
| `html`, `dirhtml`, `singlehtml`, `epub` | SVG | SVG | SVG |
| `latex` | PNG | PDF | error |
| `texinfo` | PNG | PNG | error |
| `text`, `man`, `gettext`, `linkcheck` | source | source | source |

"error" means that the build stops at the diagram, because Kroki draws the type only as SVG and the builder can't use
that. "source" means that the diagram's text appears as a code block and nothing is sent to the Kroki server. Builders
from other packages do the same when they don't declare any image formats, for example the `markdown` builder of
sphinx-markdown-builder.

## What Kroki draws for each diagram type

Kroki v0.37.1 offers these formats:

| Diagram types | SVG | PNG | PDF | JPEG |
|---|---|---|---|---|
| `actdiag`, `blockdiag`, `nwdiag`, `packetdiag`, `rackdiag`, `seqdiag` | yes | yes | yes | |
| `bpmn`, `bytefield`, `d2`, `dbml`, `excalidraw`, `goat`, `lini`, `nomnoml`, `pikchr`, `svgbob`, `wavedrom` | yes | | | |
| `c4plantuml`, `plantuml`, `structurizr` | yes | yes | yes | |
| `diagramsnet`, `ditaa`, `mermaid`, `symbolator`, `wireviz` | yes | yes | | |
| `dot`, `erd`, `graphviz`, `tikz` | yes | yes | yes | yes |
| `umlet` | yes | yes | | yes |
| `vega`, `vegalite` | yes | yes | yes | |

These are all the types you can write after `kroki`. With any other word, the build stops and lists them.
[Kroki's examples](https://kroki.io/examples.html) show what the diagrams look like.

## Exporting to DOCX, ODT or PDF

pandoc can turn the page that the `singlehtml` builder makes into DOCX or ODT, and LibreOffice can turn those into PDF.
PlantUML's SVG works there as it is, but Mermaid's needs a line in `conf.py`:

```python
kroki_html_fallback_formats = {"mermaid": "png"}
```

LibreOffice can't draw Mermaid's SVG, because its labels are HTML inside `foreignObject` and its shapes are styled
with CSS. With the setting, HTML pages contain each Mermaid diagram twice, in one `<picture>` element. Browsers show the
SVG, and pandoc takes the PNG, so the same page works for your site and for the export.

You can name other diagram types there too. A fallback must be `png` or `jpeg`, and Kroki must offer it for the diagram
type.

### Excalidraw's fonts in LibreOffice

Excalidraw writes its text in a hand-drawn font: Excalifont in current drawings (`"fontFamily": 5` in the file) and
Virgil in older ones (`"fontFamily": 1`). The font is inside the SVG, but LibreOffice only uses it when it's installed
on your system.

1. Download [Excalifont](https://excalidraw.nyc3.cdn.digitaloceanspaces.com/fonts/Excalifont-Regular.woff2) or
   [Virgil](https://excalidraw.nyc3.cdn.digitaloceanspaces.com/fonts/Virgil.woff2) from Excalidraw.
2. Convert the file to TTF, for example with `woff2_decompress`, because LibreOffice 25.2 doesn't use an installed WOFF2
   file. Then install the TTF file.
3. Virgil's file calls itself `Virgil 3 YOFF`, so fontconfig also needs an alias for it, for example in
   `/etc/fonts/local.conf`:

   ```xml
   <?xml version="1.0"?>
   <!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
   <fontconfig>
     <alias binding="same">
       <family>Virgil</family>
       <prefer><family>Virgil 3 YOFF</family></prefer>
     </alias>
   </fontconfig>
   ```

To check, run `fc-match Excalifont` or `fc-match Virgil`. It names the file you installed.
