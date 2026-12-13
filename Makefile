# makerlib: lint and test
#
#   make lint    ruff on src, tests and tools; the design docs' index (tools/design_index_check.py)
#   make test    the test suite (rendering tests need openscad on the PATH; they skip without it)
#   make forgejo-release TAG=vX.Y.Z   the Forgejo release for a pushed tag (docs/design/0010)
PYTHON ?= python3

.PHONY: lint test forgejo-release
lint:
	$(PYTHON) -m ruff check src tests tools
	$(PYTHON) tools/design_index_check.py

test:
	$(PYTHON) -m pytest -q tests

forgejo-release:
	@test -n "$(TAG)" || { echo "usage: make forgejo-release TAG=vX.Y.Z"; exit 1; }
	$(PYTHON) tools/forgejo_release.py $(TAG)
