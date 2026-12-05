.PHONY: validate sync-skills
validate:
	PYTHONPATH=src python3 -m unittest discover -s tests -v
	python3 -m compileall -q src tests

sync-skills:
	python3 scripts/sync_skills.py
