# Backend foundation

This directory contains the pinned Python foundation for the MVP-0A backend.
Application modules, Django settings, migrations, and runtime entrypoints begin in A1 and later packages.

The SHA-256 locks target CPython 3.12 on Linux, the project’s container environment.
`requirements/base.txt` contains the runtime dependencies. `requirements/dev.txt` includes the
base lock, then adds the development dependencies. Keep the direct runtime pins in
`pyproject.toml` and `requirements/base.in` in sync.

In a clean Python 3.12 virtual environment, install and check either lock from this directory.

```sh
python -m pip install --require-hashes -r requirements/base.txt
python -m pip check
```

For development, substitute `requirements/dev.txt`. The PEP 517 build-system requirement is
locked separately in `requirements/build.txt` and must be installed with hashes as well:

```sh
python -m pip install --require-hashes -r requirements/build.txt
```

Compatibility PoCs own version changes for later stages.

To regenerate the locks from the [PyPI package index](https://pypi.org/simple/), use an isolated
Python 3.12 environment with pip 26.3 and pip-tools 7.7.0. Run the commands below from this directory.
The development input includes `base.in`. When generating the development lock, resolve the
development pins against the compiled base lock and add the base lock as an install-time include.

```sh
cd requirements
export PIP_INDEX_URL=https://pypi.org/simple
pip-compile --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host \
  --output-file=base.txt base.in
{
  printf '%s\n' '-r base.txt' ''
  sed '/^-r base\.in$/d' dev.in |
    pip-compile --quiet --generate-hashes --strip-extras --no-emit-index-url \
      --no-emit-trusted-host --constraint base.txt --output-file=- -
} > dev.txt.new && mv dev.txt.new dev.txt

pip-compile --allow-unsafe --generate-hashes --strip-extras --no-emit-index-url \
  --no-emit-trusted-host --output-file=build.txt build.in
```

Verify each regenerated lock with a fresh hash-enforced installation and `pip check`. To audit
the exact pins with pip-audit 2.10.1, run the following from the `requirements` directory.
The build-system lock is audited separately because setuptools is classified as an unsafe
build tool by pip-tools.

```sh
pip-audit --strict --require-hashes --disable-pip -r base.txt
pip-audit --strict --require-hashes --disable-pip -r base.txt -r dev.txt
pip-audit --strict --require-hashes --disable-pip -r build.txt
```
