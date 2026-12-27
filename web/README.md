# Dashboard (built with Lovable)

React + Vite app, designed in Lovable, served by the FastAPI server at `/dashboard/`.

- Judges do not need Node: the built files in `web/dist/` are committed and FastAPI serves them.
- To change the UI: edit in Lovable (or here), then run `npm install` and `npm run build` in this folder, and commit `web/dist/`.
- For live development: `npm run dev` with the Vite proxy sending `/api` to http://127.0.0.1:8000.
- The admin token is typed into the dashboard and kept in memory only.

The prompt used to create it is in `LOVABLE_PROMPT.md`.
