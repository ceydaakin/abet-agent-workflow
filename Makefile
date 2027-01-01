.PHONY: check results reproduce

check:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	uv run pytest -q

# Rebuilds the tables and the demo page from the stored replies. No model needed.
results:
	uv run abet-agent evaluate
	uv run abet-agent demo

# Asks both models everything again in a folder of its own and compares reply by reply.
# Needs an Apple Silicon Mac. Delete artifacts/rerun to start over; a stopped run continues.
reproduce:
	uv run abet-agent --run artifacts/rerun ask
	uv run abet-agent --run artifacts/rerun evaluate
	uv run abet-agent --run artifacts/rerun demo
	uv run abet-agent --run artifacts/rerun compare
