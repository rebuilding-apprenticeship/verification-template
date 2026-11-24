# tally (Python)

FastAPI + psycopg 3 + redis-py. See ../README.md for what tally does.

```
uv sync                      # or: python run.py setup at the top of the repository
uv run python -m tally serve --port 8080
uv run pytest                # needs Postgres and Redis: see the track README
```
