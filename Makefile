.PHONY: install check test lint bench serve demo db demo-db demo-history recording static-site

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

# Look inside the saved reviews and answers: a SQL prompt (Python's own; nothing to install).
# Questions to try are in docs/data.md. Type .quit to leave.
db:
	uv run python -m sqlite3 "$$(uv run python -c 'from review_agent.store import default_path; print(default_path())')"

demo-db:
	uv run python -m sqlite3 "$$(uv run python -c 'from review_agent.store import default_path; print(default_path(demo=True))')"

# A made-up history of seven reviews, written only to the demo's file, so the demo can show
# "What you're getting better at". Run it again to reset the sample.
demo-history:
	uv run python -m review_agent.sample_history

# The public demo (#50): record the demo's answers, then build the static page that replays them.
# Run `make recording` after changing the server or the page's questions; a test says when.
recording:
	uv run python -m review_agent.web.record

static-site:
	sh scripts/static-site.sh site
