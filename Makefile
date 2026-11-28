.PHONY: validate
validate:
	PYTHONPATH=src python3 -m unittest discover -s tests -v
	python3 -m compileall -q src tests
