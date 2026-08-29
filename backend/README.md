# UaiTrade API

Run the safe local API with:

```bash
python -m pip install -e .
uvicorn backend.app.main:app --reload
```

Install Ollama separately, then pull a local model such as:

```bash
ollama pull qwen3:4b
```

The API creates explainable paper proposals, requires exact user confirmation,
and persists confirmed paper fills through the SQLite broker. It also exposes
read-only Freqtrade status. Keep `UAI_MODE=paper` while validating strategies.

The paper database is created at `data/uaitrade-paper.db` and is intentionally
ignored by Git. Useful routes are `/api/paper/account`,
`/api/paper/positions`, `/api/paper/orders`, `/api/paper/events`, and
`POST /api/paper/mark`.
