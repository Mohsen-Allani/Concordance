# Contributing

```bash
pip install -e ".[dev]"
make lint        # ruff
make test        # needs no API key and no PostgreSQL
```

To also run the migration tests, start a PostgreSQL and set `TEST_POSTGRES_URL` (see `tests/test_migrations.py`).

- A stage reads only the output of the one before it (L0 to L9).
- After L5, no model call and nothing random: the same input gives the same result.
- No tolerance tied to the sample documents. Read it from the document.
- A bug fix comes with a test that fails without it.
- A change in `db/models.py` needs an Alembic migration.
- Real documents, `.env` files and `data/` are never committed.
