VGMemoir

Searchable video game archive powered by a pre-built Whoosh index, PageRank ranking, a FastAPI backend, and a Vite frontend.
Prerequisites

    Python & uv (for the backend)

    Node.js & npm (for the frontend)

    Pre-built index and data files included in the submission (no re-indexing required)

1. Start the Backend (FastAPI)

From the project root:
Bash

uv run python -m uvicorn src.vgmemoir:app --reload --port 8000

Wait for Application startup complete. (the prebuilt index and PageRank cache load at startup). You can verify it at [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health).
2. Start the Frontend (Vite)

In a second terminal:
Bash

cd front-end
npm install
npm run dev

Open the local URL shown in the terminal (typically http://localhost:5173) to use the web interface.