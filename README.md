# AlertSwarm

Camera safety systems raise many false alarms. AlertSwarm is a small agent swarm that
decides whether an alert should reach a person, using plain-English site notes.

```
alert ─┬─ zone agent       (code)  is the person really inside the zone?
       ├─ evidence agent   (code)  enough frames and confidence?
       ├─ duplicate agent  (code)  already alerted?
       └─ policy agent     (LLM)   do the site notes allow this here, now?
                 │
        any code check failed? ── yes ──> suppress (no more LLM calls)
                 │ no
          skeptic agent (LLM) ──> judge (LLM) ──> send / suppress
```

Geometry and timing are done in code; the LLM is used only where language is needed.
`eval.py` compares the swarm with a single LLM call on the same labelled alerts
(accuracy, precision, recall, tokens, latency).

All data is synthetic (`data.py`). No framework: orchestration is about 50 lines of Python.

## Run

```
pip install fastapi uvicorn pytest
python -m pytest
uvicorn app:app            # http://127.0.0.1:8000
```

Without a model the LLM agents are an offline stub, so use it only to check the wiring.

## Use a real model

Any OpenAI-compatible endpoint works (OpenAI, Gemini, Groq, Ollama). PowerShell:

```
$env:LLM_BASE_URL = "<endpoint ending in /v1 or /openai>"
$env:LLM_MODEL    = "<model name>"
$env:LLM_API_KEY  = "<your key>"     # not needed for local Ollama
python eval.py
```

## Results

Not measured yet.
