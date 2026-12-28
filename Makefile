# makerlib: lint and test
#
#   make lint    ruff on src, tests and tools; the design docs' index (tools/design_index_check.py);
#                docs/materials.md against the material tables (tools/materials_doc_check.py);
#                nothing secret or real committed (tools/real-data-check, profile public of claude-practices)
#   make check-sources   fetch every source link (network; by hand, before a release that touches the tables)
#   make test    the test suite (rendering tests need openscad on the PATH; they skip without it)
#   make forgejo-release TAG=vX.Y.Z   the Forgejo release for a pushed tag (docs/design/0010)
#   make dist TAG=vX.Y.Z              the files for PyPI, built from the tag into dist/ and checked (0028);
#                                     needs `build` and `twine`. It uploads nothing
PYTHON ?= python3

.PHONY: lint test forgejo-release check-sources dist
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

dist:
	@echo "$(TAG)" | grep -qE '^v[0-9]+\.[0-9]+\.[0-9]+$$' || { echo "usage: make dist TAG=vX.Y.Z (a stable tag)"; exit 1; }
	@rm -f dist/makerlib-*
	@d=$$(mktemp -d) && trap 'rm -rf "$$d"' EXIT && git archive "$(TAG)" | tar -x -C "$$d" && $(PYTHON) -m build -o dist "$$d"
	@test -f "dist/makerlib-$(TAG:v%=%).tar.gz" || { echo "$(TAG)'s pyproject.toml says another version"; rm -f dist/makerlib-*; exit 1; }
	$(PYTHON) -m twine check --strict dist/makerlib-*
