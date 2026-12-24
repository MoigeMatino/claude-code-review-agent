.PHONY: install check test lint bench serve demo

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

# The review page, on this computer only: http://127.0.0.1:8765
#   make demo    a scripted Claude: no API key, no cost, a sample review
#   make serve   real reviews (cost money; each stops at the cap set on the page)
serve:
	uv run review-agent-serve $(ARGS)

demo:
	uv run review-agent-serve --demo $(ARGS)
