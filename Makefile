# makerlib: lint and test
#
#   make lint    ruff on src, tests and tools; the design docs' index (tools/design_index_check.py)
#   make test    the test suite (rendering tests need openscad on the PATH; they skip without it)
PYTHON ?= python3

.PHONY: lint test
lint:
	$(PYTHON) -m ruff check src tests tools
	$(PYTHON) tools/design_index_check.py

test:
	$(PYTHON) -m pytest -q tests
