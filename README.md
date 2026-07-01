# CarreerPilote AI Multi Agents Job Hunt Automation System

This workspace contains two apps:

- `frontend/` - React + Vite + Axios
- `backend/` - FastAPI + SQLite + local virtual environment

## Frontend

1. `cd frontend`
2. `npm install`
3. `npm run dev`

The frontend expects the backend at `http://localhost:8000` by default. You can override that with `VITE_API_BASE_URL`.

The dashboard lets the user upload a resume, enter a job title, and enter a city/state. It then generates the top 5 job matches, tailored resume content, cover letters, company summaries, interview questions, and a PDF download for each job.

## Backend

1. `cd backend`
2. `source .venv/bin/activate`
3. `pip install -r requirements.txt`
4. `python -m uvicorn main:app --reload`

If you want a single-command launcher from inside `backend/`, use:

`bash run-dev.sh`

The backend uses SQLite and will create `carreerpilote.db` automatically on first start.

The backend reads these environment variables from `backend/.env`:

- `OPEN_ROUTER_API` for OpenRouter job ranking and generation
- `TAVILY_API` for job and company search

## Notes

- I created the Python virtual environment at `backend/.venv`.
- Use the backend-local venv at `backend/.venv`; there is no root-level project venv.
- The dashboard history is stored in SQLite, so each hunt can be reopened later.
- The dashboard is intentionally minimal for now and acts as a welcome screen after login.
