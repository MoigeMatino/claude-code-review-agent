.PHONY: install check test lint bench

install:
	uv sync

lint:
	uv run ruff check .
	uv run ruff format --check .

test:
	uv run pytest -q

check: lint test

# Prints the plan and the most it could cost. To really run it (costs money):
#   make bench ARGS="--yes"            (also: --runs 3 --model claude-opus-5-6 --max-cost-total 5)
bench:
	uv run review-agent-bench $(ARGS)
