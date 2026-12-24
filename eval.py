"""Swarm vs single agent on the same labelled alerts. Usage: python eval.py [number_of_alerts]"""
import json
import os
import sys
from collections import Counter

from data import dataset
from swarm import default_llm, run_solo, run_swarm, stub


def score(name, run, cases):
    c, wrong = Counter(), Counter()
    tokens = seconds = 0
    for kind, alert, truth in cases:
        r = run(alert)
        c[(r["send"], truth)] += 1
        tokens += r["tokens"]
        seconds += r["seconds"]
        if r["send"] != truth:
            wrong[kind] += 1
    tp, fp, fn = c[(True, True)], c[(True, False)], c[(False, True)]
    return {"name": name, "alerts": len(cases),
            "accuracy": round((tp + c[(False, False)]) / len(cases), 3),
            "precision": round(tp / (tp + fp), 3) if tp + fp else 0.0,
            "recall": round(tp / (tp + fn), 3) if tp + fn else 0.0,
            "avg_tokens": round(tokens / len(cases)),
            "avg_seconds": round(seconds / len(cases), 2),
            "mistakes_by_kind": dict(wrong)}


if __name__ == "__main__":
    if default_llm() is stub:
        print("OFFLINE STUB: no LLM_BASE_URL set. These numbers are NOT results.\n")
    cases = dataset(int(sys.argv[1]) if len(sys.argv) > 1 else 70)
    results = [score("single agent", run_solo, cases), score("swarm", run_swarm, cases)]
    print(json.dumps(results, indent=2))
    if default_llm() is not stub:
        with open("results.json", "w") as f:
            json.dump({"model": os.environ["LLM_MODEL"], "results": results}, f, indent=2)
