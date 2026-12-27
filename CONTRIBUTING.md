# Contributing

Bug reports and wishes are welcome, and there's [a short form for each](https://github.com/InqiMe/sphinxext-kroki/issues/new/choose).
If you found a vulnerability, please report it privately, as [SECURITY.md](SECURITY.md) describes.

To change the code, open a pull request against `main`, with a test for any change in behaviour. The commands below run
on every pull request too; on your first one, they run once a maintainer has allowed it.

## Running the tests

Make a virtual environment with `uv venv`, activate it, and install the package with the tools for the tests:
`uv pip install --group dev --editable .`. The `dev` group in `pyproject.toml` names their versions, and that of
myst-parser. Then run this from the repository's root:

```bash
PYTHONPATH=src python -m pytest -q tests
```

The tests start a fake Kroki server on your computer, so they don't need a network. If you set `KROKI_LIVE_TESTS=1`,
more tests run against kroki.io itself.

To lint, run `ruff check .` and `ruff format --check .`.

## Changing the documentation

The documentation is the README and the pages in `docs/`. The tests build its examples, follow its links into the
repository, and compare its tables and several of its sentences with the code. If you reword one of those sentences,
change the pattern in the test too.

PyPI shows the README as well, so its links have to be absolute. The pages in `docs/` can use relative ones.

Each picture is what kroki.io draws from the example above it, so draw it again when you change the example. The file's
name ends with the first 12 hex digits of the SHA-256 of the diagram source, and the tests check that. One of the tests
against kroki.io compares every picture byte for byte.
