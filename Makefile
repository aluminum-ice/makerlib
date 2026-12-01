# makerlib: lint and test
#
#   make lint    ruff on src and tests
#   make test    the test suite (rendering tests need openscad on the PATH; they skip without it)
PYTHON ?= python3

.PHONY: lint test
lint:
	$(PYTHON) -m ruff check src tests

test:
	$(PYTHON) -m pytest -q tests
