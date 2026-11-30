# All commands run from the repo root. Owner: P1 (do not edit; send a question).
SYS_PY ?= $(shell command -v python3.11 || command -v python3.12 || command -v python3.13 || command -v python3)
VENV   ?= .venv
ifeq ($(OS),Windows_NT)
PY     := $(VENV)/Scripts/python
else
PY     := $(VENV)/bin/python
endif
MEMBER ?= p1

.PHONY: setup test-harness test-p1 test-p2 test-p3 test-p4 test-integration test-all eval fixtures questions clean

setup:
	test -x $(PY) || $(SYS_PY) -m venv $(VENV)   # override the interpreter with: make setup SYS_PY=/path/to/python
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements.txt $(foreach m,p1 p2 p3 p4,-r $(m)/requirements.txt)
	@echo "setup done. Next: make test-harness"

test-harness:
	$(PY) -m pytest -q tests/harness

test-p1 test-p2 test-p3 test-p4: test-%:
	$(PY) scripts/run_member_tests.py contract $*

test-integration:
	$(PY) scripts/run_member_tests.py integration $(MEMBER)

test-all:
	$(PY) scripts/run_member_tests.py all

eval:
	$(PY) scripts/eval.py

fixtures:
	$(PY) scripts/gen_fixtures.py

questions:
	@$(PY) scripts/questions.py $(MEMBER)

clean:
	rm -rf .pytest_cache data/scorecard.* data/snapshots
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
