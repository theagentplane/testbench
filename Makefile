.PHONY: install install-live install-tokenops test lint run-mas1 run-mas2 run-mas1-offline run-mas2-offline

TOKENOPS_DB ?= $(CURDIR)/tokenops.db

install:
	pip install -e ".[dev]"

install-live:
	pip install -e ".[dev,live]"

install-tokenops:
	pip install -e ".[dev,live,tokenops]"

test:
	pytest

lint:
	ruff check .
	mypy

# TokenOps-governed + live OpenAI (needs OPENAI_API_KEY).
run-mas1:
	TOKENOPS_DB=$(TOKENOPS_DB) python -m testbench.orchestrator_workers.run

run-mas2:
	TOKENOPS_DB=$(TOKENOPS_DB) python -m testbench.evaluator_optimizer.run

run-mas1-offline:
	python -m testbench.orchestrator_workers.run --no-tokenops

run-mas2-offline:
	python -m testbench.evaluator_optimizer.run --no-tokenops
