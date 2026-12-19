# CareerPath Frontend

Next.js + TypeScript interface for the Course Advisor Graph RAG backend.

## Run

```bash
cd "11.2 Graph RAG Implementation/frontend"
cp .env.local.example .env.local
npm install
npm run dev
```

Open <http://localhost:3000>.

The page displays a static catalog while the API is unavailable, but course-advisor chat requires FastAPI at `NEXT_PUBLIC_API_BASE_URL` (default: `http://localhost:8000`).

## Start the backend and seed the catalog

```bash
cd "11.2 Graph RAG Implementation/backend"
source .venv/bin/activate
python -m app.seed --dataset-id cybersoft-courses
uvicorn app.main:app --reload
```

`app.seed` is idempotent and writes only the curated `cybersoft-courses` dataset. It does not call OpenAI. The chat endpoint uses OpenAI + Neo4j Graph RAG after the seed data is available.

## Docker

The production-like Docker stack lives at the project root. Follow [the root README](../README.md) and use `docker compose up --build -d` from `11.2 Graph RAG Implementation/`.
