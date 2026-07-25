# Job Scheduler — Dispatch Board

A full-stack job scheduler that demonstrates a **priority queue (heap)**
in a real application: Flask + SQLite backend, vanilla HTML/CSS/JS
frontend.

## Features

- **Add jobs** with a name and priority (1–10, 10 = most urgent).
- **Dispatch the highest priority job first** — the heap always
  surfaces the most urgent waiting job.
- **Change a job's priority** while it's waiting — it re-sorts
  immediately.
- **View the waiting queue**, sorted by priority, with a colored
  urgency gauge on every ticket.
- **Dispatch history** — see what's already been processed.
- Data is persisted in SQLite (`backend/jobs.db`), so the queue
  survives a server restart.

## Project structure

```
job-scheduler-app/
├── backend/
│   ├── app.py            Flask REST API
│   ├── scheduler.py       Heap (priority queue) engine + lazy-deletion logic
│   ├── database.py        SQLite persistence layer
│   ├── requirements.txt
│   └── jobs.db             (created automatically on first run)
├── frontend/
│   ├── index.html          Dispatch board UI
│   ├── style.css
│   └── script.js           Talks to the Flask API
└── README.md
```

## How the heap works

- The backend keeps jobs in a Python `heapq` (a min-heap). Priorities
  are stored negated, so the min-heap behaves like a max-heap — the
  highest priority job is always at the top.
- Changing a job's priority doesn't search the heap array (that would
  be O(n)). Instead it uses **lazy deletion**: the old entry is left
  in place but flagged stale, and a new entry is pushed. Stale entries
  are silently skipped whenever they'd otherwise surface at the top.
  This keeps every operation at O(log n).
- SQLite is the source of truth for job data (so nothing is lost on
  restart); the heap is what makes finding "the next job to dispatch"
  fast instead of re-sorting everything on every request.

## Running it

### 1. Backend (Flask API + SQLite)

```bash
cd backend
pip install -r requirements.txt
python app.py
```

This starts the API at `http://127.0.0.1:5000`. A `jobs.db` SQLite
file is created automatically on first run.

### 2. Frontend (static HTML/CSS/JS)

In a separate terminal:

```bash
cd frontend
python -m http.server 8080
```

Then open `http://127.0.0.1:8080` in your browser.

> The frontend calls the API at `http://127.0.0.1:5000/api` (see the
> `API_BASE` constant at the top of `script.js`). Change that if you
> deploy the backend somewhere else.

## API reference

| Method | Endpoint                    | Body                        | Description                          |
|--------|------------------------------|------------------------------|---------------------------------------|
| GET    | `/api/jobs`                  | —                            | List waiting jobs, priority order     |
| GET    | `/api/jobs/next`             | —                            | Peek at the next job (no removal)     |
| GET    | `/api/jobs/history?limit=50` | —                            | Recently dispatched jobs              |
| POST   | `/api/jobs`                  | `{"name": str, "priority": int}` | Add a job                        |
| POST   | `/api/jobs/process`          | —                            | Dispatch (pop) the next job           |
| PATCH  | `/api/jobs/<id>/priority`    | `{"priority": int}`          | Change a waiting job's priority       |

All errors return `{"error": "message"}` with a `4xx` status code.

## Notes

- CORS is handled with a small hand-rolled `after_request` hook in
  `app.py`, so there's no `flask-cors` dependency to install.
- The dev server (`app.run(debug=True)`) is for local development
  only. For production, run behind a WSGI server such as `gunicorn`.
