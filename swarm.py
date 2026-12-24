"""AlertSwarm: a small agent swarm that decides if a camera safety alert is worth sending.

Three tool agents do the maths (zone, evidence, duplicate), two LLM agents do the
language (policy reads the site notes, skeptic argues against), a judge decides.
"""
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

MIN_FRAMES = 5
MIN_CONF = 0.5
DUP_SECONDS = 120


# ---- tool agents: plain code, because an LLM should not do arithmetic ----

def zone_agent(a):
    x, y = a["foot_point"]
    poly = a["zone"]
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return {"ok": inside, "reason": "inside zone" if inside else "outside zone"}


def evidence_agent(a):
    ok = a["frames_seen"] >= MIN_FRAMES and a["confidence"] >= MIN_CONF
    return {"ok": ok, "reason": f"{a['frames_seen']} frames at confidence {a['confidence']}"}


def duplicate_agent(a):
    dup = any(h["track_id"] == a["track_id"] and h["type"] == a["type"]
              and 0 <= a["time_s"] - h["time_s"] <= DUP_SECONDS for h in a["history"])
    return {"ok": not dup, "reason": "already alerted" if dup else "new event"}


TOOL_AGENTS = {"zone": zone_agent, "evidence": evidence_agent, "duplicate": duplicate_agent}


# ---- LLM agents ----

def chat(system, user, retries=8):
    """One JSON reply from any OpenAI-compatible endpoint. Returns (dict, tokens)."""
    body = json.dumps({
        "model": os.environ["LLM_MODEL"],
        "temperature": 0,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "alert-swarm"}
    if os.environ.get("LLM_API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["LLM_API_KEY"]
    url = os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions"
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=60) as r:
                out = json.load(r)
            text = out["choices"][0]["message"]["content"]
            reply = json.loads(text[text.index("{"):text.rindex("}") + 1])
            if not isinstance(reply.get("ok"), bool):
                raise ValueError("reply has no boolean 'ok'")
            return reply, out.get("usage", {}).get("total_tokens", 0)
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as e:
            if attempt == retries - 1:
                raise RuntimeError(f"LLM call failed after {retries} tries: {e}") from e
            limited = getattr(e, "code", None) == 429
            if limited and int(e.headers.get("retry-after") or 0) > 120:
                raise RuntimeError("LLM quota used up: retry-after is " + e.headers["retry-after"] + "s") from e
            time.sleep(31 if limited else 2 ** min(attempt, 4))  # free tiers rate-limit


def stub(system, user):
    """Offline stand-in that approves everything. For plumbing tests only, never for scores."""
    return {"ok": True, "reason": "offline stub"}, 0


def default_llm():
    return chat if os.environ.get("LLM_BASE_URL") else stub


JSON_RULE = ' Reply with JSON only: {"ok": true or false, "reason": "one short sentence"}.'

POLICY = ("You are the policy agent. Read the site notes and decide whether they allow this "
          "behaviour for this zone at this time. ok=true means the alert is still a violation; "
          "ok=false means a note exempts it. Notes about other zones, other alert types or "
          "expired time windows do not exempt." + JSON_RULE)
SKEPTIC = ("You are the skeptic agent. Look for a concrete reason in the other agents' findings "
           "that this alert is a false alarm. ok=true if you find none." + JSON_RULE)
JUDGE = ("You are the judge. Send the alert (ok=true) only if every finding supports it. "
         "Any failed finding means ok=false." + JSON_RULE)
SOLO = ("Decide whether this camera alert should be sent (ok=true). Send it only if the foot point "
        f"is inside the zone polygon, it was seen in at least {MIN_FRAMES} frames with confidence "
        f"at least {MIN_CONF}, the same track and type was not alerted in the last {DUP_SECONDS} "
        "seconds, and no site note exempts it for this zone and time." + JSON_RULE)


def run_swarm(alert, llm=None):
    llm = llm or default_llm()
    start = time.perf_counter()
    facts = {k: alert[k] for k in ("type", "zone_name", "clock", "site_notes")}
    with ThreadPoolExecutor() as pool:
        policy_job = pool.submit(llm, POLICY, json.dumps(facts))
        findings = {name: fn(alert) for name, fn in TOOL_AGENTS.items()}
        findings["policy"], tokens = policy_job.result()

    # handoff: a failed tool check is final, so don't pay for the debate
    failed = [n for n in TOOL_AGENTS if not findings[n]["ok"]]
    if failed:
        verdict = {"ok": False, "reason": "rejected by " + ", ".join(failed)}
    else:
        findings["skeptic"], t1 = llm(SKEPTIC, json.dumps({"alert": facts, "findings": findings}))
        verdict, t2 = llm(JUDGE, json.dumps(findings))
        tokens += t1 + t2
    return {"send": verdict["ok"], "reason": verdict["reason"], "findings": findings,
            "tokens": tokens, "seconds": round(time.perf_counter() - start, 2)}


def run_solo(alert, llm=None):
    """Baseline: one LLM call doing the whole job."""
    start = time.perf_counter()
    reply, tokens = (llm or default_llm())(SOLO, json.dumps(alert))
    return {"send": reply["ok"], "reason": reply["reason"], "tokens": tokens,
            "seconds": round(time.perf_counter() - start, 2)}
