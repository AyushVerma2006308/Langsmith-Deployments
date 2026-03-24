# LangGraph Studio Setup (Windows)

This project is wired for Studio with:

- `langgraph.json` at repo root
- graph entrypoint: `./promo_pipeline/graph.py:pipeline`
- env file: `.env`

## 1) Use Python 3.11 for Studio CLI

LangGraph Studio CLI requires Python 3.11+.

```powershell
py -3.11 -m venv .venv311
.\.venv311\Scripts\Activate.ps1
python -m pip install -U pip
pip install -U "langgraph-cli[inmem]"
pip install -r requirements.txt
```

## 2) Run Studio locally

```powershell
langgraph dev
```

This starts the local LangGraph API and opens Studio where you can visualize nodes/edges and run traces.

## 3) LangSmith tracing

Ensure `.env` contains:

- `LANGSMITH_API_KEY`
- `LANGSMITH_TRACING=true`
- `LANGSMITH_PROJECT=promo-pipeline`

`PYTHONPATH=promo_pipeline` is also set in `.env` so module imports resolve in Studio.

