PYTHON ?= python3
.PHONY: validate sync-skills
validate:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v
	$(PYTHON) -m compileall -q src tests

sync-skills:
	$(PYTHON) scripts/sync_skills.py
