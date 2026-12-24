# AlertSwarm

Camera safety systems raise many false alarms. AlertSwarm is a small agent swarm that
decides whether an alert should reach a person, using plain-English site notes.

## In plain words

A camera says "someone has no helmet". Before a person is disturbed, a few small checkers look at it: is the person really in the area, was it seen clearly, was it already reported, and does a site note allow it today? Only an alert that survives all of them is sent.

## Flow

```mermaid
flowchart TD
    A[Camera alert + site notes] --> Z["Zone agent (code)"]
    A --> E["Evidence agent (code)"]
    A --> D["Duplicate agent (code)"]
    A --> P["Policy agent (LLM)"]
    Z --> G{All code checks pass?}
    E --> G
    D --> G
    G -- no --> X[Suppress]
    G -- yes --> S["Skeptic agent (LLM)"]
    P --> S
    S --> J["Judge agent (LLM)"]
    J -- every finding supports it --> Y[Send alert]
    J -- otherwise --> X
```

## Sample output

The three code agents on one alert of each type (real output, no model needed):

```text
scenario          zone                 evidence                            duplicate
real              pass  inside zone    pass  31 frames at confidence 0.8      pass  new event
outside_zone      FAIL  outside zone   pass  31 frames at confidence 0.8      pass  new event
weak_evidence     pass  inside zone    FAIL  31 frames at confidence 0.24     pass  new event
duplicate         pass  inside zone    pass  31 frames at confidence 0.8      FAIL  already alerted
exempt            pass  inside zone    pass  31 frames at confidence 0.8      pass  new event
note_other_zone   pass  inside zone    pass  31 frames at confidence 0.8      pass  new event
note_expired      pass  inside zone    pass  31 frames at confidence 0.8      pass  new event
```

The last three scenarios pass every code check on purpose: telling them apart needs the policy agent to read the site notes. **LLM agent output is not shown because no real model has been run yet.**

## Design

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
