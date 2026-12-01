# Tooling

Every automated check, what it enforces, and where it runs. The same checks run in three places:
as **pre-commit** hooks on your machine, as a **pre-push** hook, and in **CI**. CI is the one that
gates a merge.

## The checks

| Check | Enforces | Config | Where |
|---|---|---|---|
| `ruff check` | style and correctness: pycodestyle, pyflakes, isort, pyupgrade, bugbear, pydocstyle (NumPy), pep8-naming, complexity <= 10, annotations | `ruff.toml` | commit, CI |
| `ruff format` | one formatting, line length 100 | `ruff.toml` | commit, CI |
| `mypy` | static types (`py.typed` is shipped); CI runs it with `--ignore-missing-imports` | `mypy.ini` | commit, CI |
| `interrogate` | docstring coverage of `src/geopulse` stays at or above 85 % | `.pre-commit-config.yaml` | commit, CI |
| `pylint` (duplicate-code only) | no block of 15 or more identical lines in two places | `.pylintrc` | commit, CI |
| version drift | the version literal lives only in `_version.py` and `CHANGELOG.md` | `scripts/check_no_version_drift.py` | commit, CI |
| file hygiene | trailing whitespace, final newline, valid YAML and TOML, no file over 500 KB | pre-commit | commit |
| `gitlint` | Conventional Commits: allowed types, **title at most 80 characters**, no `wip`/`tmp`/`temp`/`todo`, body lines at most 300 | `.gitlint` | commit (warn only), **CI (hard, every non-merge commit)** |
| wheel and sdist build | packaging still works, and the TOML data ships | `pyproject.toml` | pre-push |
| `sphinx-build -W` | the documentation builds with **zero warnings** (stale `docs/api/_autosummary` is cleared first) | `docs/conf.py` | pre-push |
| `pytest` | the test suite on Python 3.11, 3.12 and 3.13 across Linux, macOS and Windows (a pull request runs macOS on 3.13 only) | `pyproject.toml` | CI |
| Codecov | project coverage and the coverage of each patch | `codecov.yml` if present | CI |

## Running them

```bash
pip install -e ".[dev]"
pre-commit install --hook-type pre-commit --hook-type commit-msg --hook-type pre-push
pre-commit run --all-files          # everything the commit hooks run
ruff check src tests && ruff format --check src tests
mypy src/geopulse/ --ignore-missing-imports
pylint --rcfile=.pylintrc src/geopulse/
pytest tests/ -m "not slow and not benchmark" --cov=geopulse
```

Use the project's development environment for the hooks: an old `pylint` or `astroid` can crash on
the code and report a false failure.

The `Makefile` wraps the common commands; `make help` lists them:

| Target | Runs |
|---|---|
| `make lint` | `ruff check`, `ruff format --check`, `mypy src`, `pylint` |
| `make test` | `pytest tests --cov` |
| `make docs` | the site with warnings as errors, into `docs/_build/html` |
| `make docs-serve` | `make docs`, then serves it on <http://localhost:8000> |
| `make doc-figures` | `scripts/make_doc_figures.py` |
| `make example-docs` | `scripts/gen_example_docs.py` |
| `make params-table` | `scripts/gen_param_table.py` |

Pass `PYTHON=/path/to/python` to use a specific interpreter.

## What CI does differently

The CI lint job installs only `ruff mypy interrogate pylint gitlint` in a clean environment, without
the package's dependencies, so a check that passes on your machine because a library is installed can
still fail there. It also checks out the **full history** and runs gitlint on every commit that is not
a merge, so a bad commit title fails the job in seconds even when the code is perfect.

A single commit per pull request keeps that cheap, and the pull-request title is what lands on `main`.
A squash merge appends ` (#NN)` to that title, and gitlint checks the result on the push to `main`, so
keep the pull-request title at most 74 characters.

GitHub-hosted macOS runners are scarce, so a pull request runs the test suite on macOS with Python
3.13 only (7 test jobs); a push to `main` runs the full matrix of three systems and three Python
versions. A new push to a pull request cancels its older, outdated run; runs on `main` are never
cancelled. Both rules are in `.github/workflows/ci.yml`.

## Rules for the checks themselves

* Never skip a hook (`--no-verify`) to get past a failure; fix the cause.
* A per-file ignore in `ruff.toml` is for stubs only, and is removed when the stub becomes real code.
* A `# noqa` carries a reason after it.
