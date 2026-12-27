# The cache, and building offline

The extension keeps every picture it gets from the Kroki server, so a build only asks for those it doesn't have yet.
These saved pictures are the cache.

## When a diagram is drawn again

A diagram is drawn again when you change its source, its type or the address of the server, or when a builder needs it
in another format. The name of each cached file is made from these four things, so an old picture is never used for a
changed diagram.

Sometimes the pictures should change although your diagrams haven't, for example after an update of the Kroki server.
You can always delete the cache safely. To have every diagram drawn again, delete it and build with `-a`. The option
alone isn't enough, because the build would take the old pictures from the cache.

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
- The pictures only count for the `kroki_url` they were drawn with. If you change the address, they're drawn again.
- If a picture is missing, the build still asks the server for it and saves it in the directory. If it can't reach the
  server, it stops and names the diagram's page and line.
