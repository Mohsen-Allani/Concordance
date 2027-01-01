# Concordance

A web app that compares the purchase order, the delivery note and the invoice of one purchase, and shows every quantity or price that does not match.

![Three documents that disagree are uploaded as one PDF, read by the app, compared line by line and turned into a report](docs/demo.webp)

The companies, people and documents shown here are invented.

![The matched lines of a purchase, the dashboard and the page where unclear lines are settled](docs/app.png)

## Background

I worked on this project during my summer 2026 internship at UlyTech, which started on 1 July 2026.

Companies often do this check by hand. It is slow, and mistakes are easy to miss: scans are crooked, and each supplier writes the same product in its own way.

## What it does

- **Reads scans and digital PDFs**: crooked pages are straightened and cleaned, then an AI model (Gemini) turns each document into data.
- **Checks the amounts**: every line, the discounts, the VAT and the totals of each document.
- **Matches the lines**: delivered and invoiced products are compared with the order, by reference first and then by description.
- **Asks when it is not sure**: you settle unclear lines, correct a value or merge lines, and the result is calculated again.
- **Reports and history**: a PDF report for each purchase, a dashboard, and private accounts.

## How it works

![One PDF goes through four steps: clean the scans, read each page with Gemini, check the amounts, match the lines. The result is a report](docs/how-it-works.png)

Only the reading step calls Gemini. Its answer is saved, so the later steps can run again for free and always give the same result. [docs/architecture.md](docs/architecture.md) explains each stage.

## Run the app

You need Python 3.11 or newer, Node.js 20 or newer, PostgreSQL 14 or newer and a [Gemini API key](https://aistudio.google.com/apikey). The PDF reports also need the Pango library ([how to install it](docs/operations.md#pango-for-the-pdf-reports)).

```bash
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env
```

Fill in `.env`: the address of an empty PostgreSQL database, a long random `SECRET_KEY` and your `GEMINI_API_KEY`. Then create the tables and start the server:

```bash
alembic upgrade head
concordance serve            # port 8000
```

In a second terminal, start the interface and create an account at `http://localhost:5173`:

```bash
cd frontend
npm install
npm run dev
```

With Docker, `docker compose up --build` starts everything, PostgreSQL included. `.env` still needs the two keys.

To try it without the web app or a database, `concordance run --no-db` analyses the PDF in `samples/` and writes the report in `data/outputs/`.

Your documents are sent to Gemini to be read. Check that you are allowed to share them.

## Run the tests

The tests use a temporary SQLite database and prepared answers in place of Gemini, so they need no key.

```bash
pytest
```

## Structure

```
src/concordance/
  stages/        from the PDF to clean data
  validation/    amounts of each document
  comparison/    matching of the lines
  reporting/     PDF report
  db/            PostgreSQL tables
  webapp/        API (FastAPI)
frontend/        interface (React)
migrations/      database versions
tests/
samples/         one invented purchase
docs/            architecture, API, operations
```

## Authors

[Mohsen Allani](https://github.com/Mohsen-Allani) and [Mariem Boughizene](https://github.com/Boug-Mariem).

## License

[MIT](LICENSE)
