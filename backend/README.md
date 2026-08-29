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

The API only creates paper-run intents and performs a read-only Freqtrade
status probe. Keep `UAI_MODE=paper` while validating strategies.
