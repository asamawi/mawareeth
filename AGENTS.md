# Working in this repository

## Tests

- Locally, run only the tests for the files you changed: `uv run python scripts/test_changed.py` (add `--list` to see the selection first). It needs PostgreSQL; see "Tests" in [README.md](README.md).
- Do not run the full Django suite locally. GitHub Actions runs it on every pull request.
- Never start two local test runs at once, and use at most two workers: more have run a local PostgreSQL out of memory.
- For the web app, see [web/README.md](web/README.md) and [web/AGENTS.md](web/AGENTS.md).
