.PHONY: install install-live install-tokenops test lint run run-mas1 run-mas2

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

# Needs OPENAI_API_KEY in the environment (TokenOps loads TOKENOPS_* from .env).
run: run-mas1

run-mas1:
	python -m testbench.orchestrator_workers.run

run-mas2:
	python -m testbench.evaluator_optimizer.run
