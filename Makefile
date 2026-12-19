# makerlib: lint and test
#
#   make lint    ruff on src, tests and tools; the design docs' index (tools/design_index_check.py);
#                docs/materials.md against the material tables (tools/materials_doc_check.py);
#                nothing secret or real committed (tools/real-data-check, profile public of claude-practices)
#   make check-sources   fetch every source link (network; by hand, before a release that touches the tables)
#   make test    the test suite (rendering tests need openscad on the PATH; they skip without it)
#   make forgejo-release TAG=vX.Y.Z   the Forgejo release for a pushed tag (docs/design/0010)
PYTHON ?= python3

.PHONY: lint test forgejo-release check-sources
lint:
	$(PYTHON) -m ruff check src tests tools
	$(PYTHON) tools/design_index_check.py
	$(PYTHON) tools/materials_doc_check.py
	$(PYTHON) tools/real-data-check/real_data_check.py

check-sources:
	$(PYTHON) tools/source_links_check.py

test:
	$(PYTHON) -m pytest -q tests
	$(PYTHON) tools/real-data-check/test_real_data_check.py

forgejo-release:
	@test -n "$(TAG)" || { echo "usage: make forgejo-release TAG=vX.Y.Z"; exit 1; }
	$(PYTHON) tools/forgejo_release.py $(TAG)
