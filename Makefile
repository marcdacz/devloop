PYTHON ?= python3
.PHONY: validate check-skills
validate: check-skills
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v
	$(PYTHON) -m compileall -q src tests scripts

check-skills:
	$(PYTHON) scripts/install_skills.py --check

# Fast, offline grader regressions; no model calls.
.PHONY: eval eval-prepare eval-live
eval:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -p 'test_eval*.py' -v

# Optional case selection and live model override.
EVAL_ARGS = $(if $(EVAL_CASE),--case $(EVAL_CASE)) $(if $(EVAL_PROFILE),--profile $(EVAL_PROFILE))
eval-prepare:
	$(PYTHON) evals/launch.py $(EVAL_ARGS)

eval-live:
	$(PYTHON) evals/launch.py --live $(EVAL_ARGS) $(if $(MODEL),--model $(MODEL))
