# Edda's Writ frontend

This is a Next.js presentation layer for the existing Python game backend. It does not reimplement game rules, authorization, persistence, or research scoring.

## Run locally

From the repository root, start the existing Python backend:

```powershell
py -3 -m eddas_writ.web
```

Then, in another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`. Next.js proxies `/api/*` to the Python backend. Set `PYTHON_BACKEND_URL` when the backend runs on another host.

On Windows, `Play_Next.cmd` starts the Python backend in a separate terminal and runs the Next.js development server.

The Python backend remains the source of truth. The existing CLI, standard-library browser edition, research runner, SQLite stores, and authorization gate remain available and are not replaced by this frontend.
