# GeoPulse developer shortcuts. Every target wraps a command documented in docs/dev/tooling.md;
# run `make help` for the list. Use another interpreter with `make PYTHON=/path/to/python <target>`.

PYTHON ?= python
DOCS_OUT ?= docs/_build/html
PORT ?= 8000

.DEFAULT_GOAL := help
.PHONY: help doc-figures example-docs params-table docs docs-serve test lint

help:  ## list the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  %-14s %s\n", $$1, $$2}'

doc-figures:  ## regenerate the PNGs in docs/figures (byte-identical on rerun)
	$(PYTHON) scripts/make_doc_figures.py

example-docs:  ## regenerate the pages in docs/examples from the example scripts
	$(PYTHON) scripts/gen_example_docs.py

params-table:  ## regenerate the parameters table in docs/user/parameters.md
	$(PYTHON) scripts/gen_param_table.py

docs:  ## build the HTML site with warnings as errors
	rm -rf docs/api/_autosummary
	$(PYTHON) -m sphinx -E -W --keep-going -b html docs $(DOCS_OUT)

docs-serve: docs  ## build the site and serve it on http://localhost:$(PORT)
	$(PYTHON) -m http.server $(PORT) --directory $(DOCS_OUT)

test:  ## run the test suite with coverage
	$(PYTHON) -m pytest tests --cov

lint:  ## ruff, ruff format check, mypy and pylint
	$(PYTHON) -m ruff check src tests scripts
	$(PYTHON) -m ruff format --check src tests scripts
	$(PYTHON) -m mypy src
	$(PYTHON) -m pylint --rcfile=.pylintrc src/geopulse/
