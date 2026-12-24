"""Web demo: pick a scenario, watch each agent vote. Run: uvicorn app:app"""
import random

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from data import KINDS, make_alert
from swarm import default_llm, run_swarm, stub

app = FastAPI(title="AlertSwarm")

PAGE = """<!doctype html><meta charset=utf-8><title>AlertSwarm</title>
<style>body{font:16px system-ui;max-width:760px;margin:2rem auto;padding:0 1rem}
pre{background:#f4f4f4;padding:1rem;white-space:pre-wrap}li{margin:.3rem 0}</style>
<h1>AlertSwarm</h1><p>__MODE__</p>
<select id=k>__OPTIONS__</select> <button onclick=go()>Run swarm</button>
<h2 id=v></h2><ul id=f></ul><pre id=a></pre>
<script>
async function go(){
 v.textContent='Running...';f.replaceChildren();a.textContent='';
 const r=await fetch('/demo/'+k.value);
 if(!r.ok){v.textContent='Error: '+(await r.text());return}
 const d=await r.json();
 v.textContent=(d.result.send?'SEND ALERT':'SUPPRESS')+' - '+d.result.reason;
 for(const [n,x] of Object.entries(d.result.findings)){
  const li=document.createElement('li');li.textContent=(x.ok?'✅ ':'❌ ')+n+': '+x.reason;f.append(li)}
 a.textContent=JSON.stringify(d.alert,null,1);
}
</script>"""


@app.get("/", response_class=HTMLResponse)
def home():
    mode = ("Offline stub: the LLM agents approve everything. Set LLM_BASE_URL for real answers."
            if default_llm() is stub else "Using a live LLM.")
    options = "".join(f"<option>{k}</option>" for k in KINDS)
    return PAGE.replace("__MODE__", mode).replace("__OPTIONS__", options)


@app.get("/demo/{kind}")
def demo(kind: str):
    if kind not in KINDS:
        raise HTTPException(404, "unknown scenario")
    alert = make_alert(kind, random.Random())
    try:
        return {"alert": alert, "result": run_swarm(alert)}
    except RuntimeError as e:
        raise HTTPException(502, str(e))
