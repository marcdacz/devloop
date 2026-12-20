PYTHON ?= python3
.PHONY: validate check-skills
validate: check-skills
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v
	$(PYTHON) -m compileall -q src tests scripts

check-skills:
	$(PYTHON) scripts/install_skills.py --check
