# WikiForge

A knowledge compilation system that converts uploaded folders of mixed file types (PDF, images, Office docs, HTML, Markdown, audio) into a layered, interconnected Wiki with LLM-powered ingestion, querying, and maintenance.

## Architecture

Four-layer system: **Storage → Knowledge Compiler → Agent Engine → Web UI**

- **Storage**: Raw files, DoclingDocument JSON, Wiki Markdown (L0/L1/L2), DAG (SQLite), Vectors (ChromaDB), Logs
- **Knowledge Compiler**: Docling parsing, L0/L1/L2 layer generation, DAG compression, link engine
- **Agent Engine**: Agent loop with tools, context engineering, sub-agent coordination
- **Web UI**: Progressive disclosure Wiki browser, graph view, chat Q&A

## Quick Start

### Local Development

```bash
# Backend
cd backend
pip install -e ".[dev]"
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

### Docker

```bash
docker-compose up
```

Access at http://localhost:3000

## Configuration

Copy `backend/.env.example` to `backend/.env` and set your API keys:

```
LLM_PROVIDER=openai
OPENAI_API_KEY=your-key-here
```

## License

MIT
