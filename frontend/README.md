# Interface

The web interface of Concordance, in React 18 and Vite. It uses the API described in [docs/api.md](../docs/api.md).

```bash
npm install
npm run dev        # http://localhost:5173
npm run build      # optimised version, in dist/
```

Vite passes `/api` on to `http://localhost:8000`. For a backend elsewhere, set `VITE_API_TARGET` in `frontend/.env.local`.

| Address | Screen |
|---|---|
| `/` | Home page |
| `/login`, `/register` | Log in, create an account |
| `/app` | Dashboard |
| `/app/analyses/new` | Upload a PDF and follow its five steps |
| `/app/analyses` | History, with filters, search and sorting |
| `/app/reviews` | Analyses waiting for a decision |
| `/app/analyses/:id` | One analysis: summary, matching, amounts, documents, review |

```
src/
  api/          calls to the API, session token
  context/      session and notifications
  lib/          formats, statuses, reading of the comparison, revisions
  components/   buttons, cards, tables, layout, chart
  pages/        one file per screen; analysis/ holds the five tabs
  styles/       colours and style sheets
```
