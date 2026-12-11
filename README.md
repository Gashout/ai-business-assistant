# AI Business Assistant

An AI assistant that answers customer questions using a business's own documents (RAG),
with guardrails against prompt injection and an n8n automation for lead capture.

> 🚧 Work in progress, being built in public. Follow along on [LinkedIn](https://www.linkedin.com/in/ahmed-gashout-73698320a/).

## Stack
- **Frontend:** Next.js, TypeScript, Tailwind *(Day 3)*
- **Backend:** Python, FastAPI
- **AI:** Google Gemini (embeddings + chat)
- **Database:** PostgreSQL + pgvector
- **Automation:** n8n

## Run locally

```bash
# 1. Start the database
docker compose up -d

# 2. Start the backend
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then put your Gemini key in .env
uvicorn app.main:app --reload

# 3. Open http://localhost:8000/health  ->  {"status": "ok"}
#    Interactive API docs: http://localhost:8000/docs

# 4. Run tests
pytest
```

## Roadmap
- [x] Day 1: project setup, health check, database
- [ ] Days 1–2: document upload, chunking, embeddings
- [ ] Days 3–5: RAG chat with source citations + chat UI
- [ ] Days 6–8: guardrails, rate/cost limits, prompt-injection defense
- [ ] Days 9–10: n8n lead automation
- [ ] Days 11–12: tests, CI, answer-quality evaluation
- [ ] Days 13–14: deployment, demo video
