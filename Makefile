.PHONY: install install-live test lint run-mas1 run-mas2 run-mas1-live run-mas2-live

install:
	pip install -e ".[dev]"

install-live:
	pip install -e ".[dev,live]"

test:
	pytest

lint:
	ruff check .
	mypy

run-mas1:
	python -m testbench.orchestrator_workers.run

run-mas2:
	python -m testbench.evaluator_optimizer.run

run-mas1-live:
	python -m testbench.orchestrator_workers.run --live

run-mas2-live:
	python -m testbench.evaluator_optimizer.run --live
