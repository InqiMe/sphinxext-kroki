# The cache, and building offline

The extension keeps every picture it gets from the Kroki server, so a build only asks for those it doesn't have yet.
These saved pictures are the cache.

## When a diagram is drawn again

A diagram is drawn again when you change its source or its type, or when a builder needs it in another format. The name
of each cached file is made from these three things, so an old picture is never used for a changed diagram.

The address of the server isn't one of them. When you change it, the build goes on using the pictures you have, whichever
server drew them.

Sometimes the pictures should change although your diagrams haven't, for example after an update of the Kroki server or
when you move to another one. You can always delete the cache safely, as long as the build can ask a server. To have
every diagram drawn again, delete it and build with `-a`. The option alone isn't enough, because the build would take the
old pictures from the cache.

## Where the cache is

It is a directory called `kroki` inside Sphinx's doctree directory. With `sphinx-build -M`, which is how `make` runs it,
that is `<build directory>/doctrees/kroki`. With `-b`, it is `<output directory>/.doctrees/kroki`.

With `-M`, all builders share it. With `-b`, builders that write to different output directories don't.

The extension never deletes a picture, so old ones stay until you delete the cache. `make clean` deletes it together
with the rest of the build.

## Building offline

You can keep the pictures with your docs instead. Set a directory for them in `conf.py`:

```python
kroki_cache_dir = "diagrams"
```

A relative path starts at the directory that holds `conf.py`, and all builders share the directory. Build once while the
server can be reached, and commit the directory. From then on, the build finds every picture there and doesn't contact
the server at all, which is handy for a CI job without a network.

- Before you commit, build with every builder you need offline, such as `html` and `latex`, because they use different
  formats.
- If a picture is missing, the build still asks the server for it and saves it in the directory. If it can't reach the
  server, it stops and names the diagram's page and line.
- To have the pictures drawn anew, delete the old ones and build with `-a`. The directory may hold files of your own, so
  delete only those whose names are 64 letters and digits, with an ending such as `.svg`.

### Never asking a server

Some firms don't let a build send anything out. For that, set the address to `None` in `conf.py`:

```python
kroki_url = None
```

Now the build never asks a server. It uses the pictures it has, and if some are missing, it stops and names them together
with their pages and lines. The next build may name others, for example those of a second LaTeX document.

Keep `kroki_cache_dir` set as above, so that everybody gets the pictures. Only the person who draws them gives the
address, on the command line. They add `-D kroki_url=<address>` to the usual build, and `-a` so that Sphinx also writes
the pages that haven't changed. Then they commit the new pictures.

To switch the server off for a single build only, pass `-D kroki_url=` with nothing after the equals sign.
