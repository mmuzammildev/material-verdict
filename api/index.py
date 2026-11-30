"""
Delta War-Room — live backend.

One FastAPI app that:
  - serves the page (public/index.html) for local dev
  - exposes POST /api/investigate, which runs the real agent crew
    (Context -> Bear -> Bull -> Chair) through the Agent-A-Thon LiteLLM
    gateway and STREAMS each agent's tokens back as NDJSON.

Self-contained on purpose: Vercel's Python runtime bundles this file, so
keeping the agent logic here (not in a sibling module) avoids import issues.

Local run:
    pip install -r requirements.txt
    uvicorn api.index:app --reload --port 8000
    # open http://localhost:8000

Env (from .env locally, or Vercel env vars):
    LITELLM_API_KEY        your key   (required)
    LITELLM_BASE_URL       gateway    (defaults to the deck's URL)
    LITELLM_SONNET_MODEL   claude-sonnet-5-5
    LITELLM_HAIKU_MODEL    claude-haiku
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from openai import OpenAI

# --- config ---------------------------------------------------------------
BASE_URL = os.environ.get(
    "LITELLM_BASE_URL",
    "https://apissidevbuddy-qa.ssidecisions.com/litellm/v1",
)
HAIKU = os.environ.get("LITELLM_HAIKU_MODEL", "claude-haiku")
SONNET = os.environ.get("LITELLM_SONNET_MODEL", "claude-sonnet-5-5")


def get_client() -> OpenAI:
    key = os.environ.get("LITELLM_API_KEY")
    if not key:
        raise RuntimeError("LITELLM_API_KEY is not set (check your .env).")
    return OpenAI(api_key=key, base_url=BASE_URL)


# --- agent prompts --------------------------------------------------------
CONTEXT_SYS = (
    "You are a filings analyst. In 3 short bullet points, under ~50 words "
    "total, state: the section, what concretely changed between the two "
    "versions, and whether the language got stronger or weaker. No opinion "
    "on materiality yet. No preamble."
)
BEAR_SYS = (
    "You are the BEAR on an investment committee. In 3-4 tight sentences, "
    "under ~75 words total, argue why THIS filing change is material and "
    "concerning. Lead with the claim — no preamble, do not restate the "
    "change. Quote the key wording once. Do not hedge."
)
BULL_SYS = (
    "You are the BULL on an investment committee. The bear called this "
    "alarming. In 3-4 tight sentences, under ~75 words total, argue it is "
    "routine disclosure or over-read, and rebut the bear's strongest point. "
    "No preamble; do not restate the change. Do not hedge."
)
CHAIR_SYS = (
    "You are the CHAIR of the committee. You have heard the bear and the "
    "bull. Reply in EXACTLY this format, each on its own line, and keep it "
    "tight:\n"
    "MATERIALITY: <an integer 1-10>\n"
    "CONFIDENCE: <an integer 0-100, how sure you are of this call>\n"
    "LEANED: <SKEPTIC, OPTIMIST, or SPLIT — whose argument carried more weight>\n"
    "VERDICT: <one short line>\n"
    "PLAIN: <one sentence a non-expert understands, naming the real-world "
    "stakes in human terms — no finance jargon>\n"
    "WHY: <exactly 2 sentences weighing both sides>\n"
    "WATCH NEXT: <one concrete thing an analyst should track, one line>"
)


# --- streaming LLM call ---------------------------------------------------
def stream_call(client, model, system, user, max_tokens=500):
    """Yield content deltas from the gateway as they arrive."""
    resp = client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        stream=True,
        timeout=40,  # don't let a hung gateway freeze the stream forever
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    for chunk in resp:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


def parse_ruling(text: str) -> dict:
    """Pull the chair's MATERIALITY / VERDICT / WHY / WATCH NEXT fields."""
    def first_line(label):
        m = re.search(label + r"\s*:?\s*(.+)", text, re.I)
        return m.group(1).splitlines()[0].strip() if m else ""

    def block(label, nxt):
        m = re.search(
            label + r"\s*:?\s*(.+?)(?:\n\s*" + nxt + r"|\Z)", text, re.I | re.S
        )
        return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""

    score_m = re.search(r"MATERIALITY\s*:?\s*(\d{1,2})", text, re.I)
    score = int(score_m.group(1)) if score_m else 5
    score = max(1, min(10, score))

    conf_m = re.search(r"CONFIDENCE\s*:?\s*(\d{1,3})", text, re.I)
    confidence = max(0, min(100, int(conf_m.group(1)))) if conf_m else None

    leaned_m = re.search(r"LEANED\s*:?\s*(SKEPTIC|OPTIMIST|SPLIT)", text, re.I)
    leaned = leaned_m.group(1).upper() if leaned_m else None

    return {
        "score": score,
        "confidence": confidence,
        "leaned": leaned,
        "verdict": first_line("VERDICT") or "See the committee's reasoning.",
        "plain": first_line("PLAIN"),
        "why": block("WHY", "WATCH"),
        "watch": block(r"WATCH(?:\s*NEXT)?", "$a"),  # $a never matches -> to end
    }


# --- the orchestrator: yields event dicts ---------------------------------
def investigate(delta: str):
    client = get_client()

    yield {"type": "start", "agent": "context"}
    ctx = ""
    for tok in stream_call(client, HAIKU, CONTEXT_SYS, delta, 200):
        ctx += tok
        yield {"type": "token", "agent": "context", "text": tok}
    yield {"type": "end", "agent": "context"}

    yield {"type": "start", "agent": "bear"}
    bear = ""
    bear_in = f"CHANGE:\n{delta}\n\nCONTEXT:\n{ctx}"
    for tok in stream_call(client, SONNET, BEAR_SYS, bear_in, 220):
        bear += tok
        yield {"type": "token", "agent": "bear", "text": tok}
    yield {"type": "end", "agent": "bear"}

    yield {"type": "start", "agent": "bull"}
    bull = ""
    bull_in = f"CHANGE:\n{delta}\n\nCONTEXT:\n{ctx}\n\nBEAR'S CASE:\n{bear}"
    for tok in stream_call(client, SONNET, BULL_SYS, bull_in, 220):
        bull += tok
        yield {"type": "token", "agent": "bull", "text": tok}
    yield {"type": "end", "agent": "bull"}

    yield {"type": "start", "agent": "chair"}
    chair = ""
    chair_in = f"CHANGE:\n{delta}\n\nBEAR:\n{bear}\n\nBULL:\n{bull}"
    for tok in stream_call(client, SONNET, CHAIR_SYS, chair_in, 240):
        chair += tok
    ruling = parse_ruling(chair)
    yield {"type": "ruling", **ruling}
    yield {"type": "done"}


# --- app ------------------------------------------------------------------
app = FastAPI(title="Delta War-Room")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


MAX_INPUT = 8000  # cap pasted text: protects latency, cost, and the $25 key


@app.post("/api/investigate")
def investigate_route(payload: dict):
    delta = (payload.get("delta") or "").strip()[:MAX_INPUT]

    def gen():
        if not delta:
            yield json.dumps({"type": "error", "message": "No filing text."}) + "\n"
            return
        try:
            for ev in investigate(delta):
                yield json.dumps(ev) + "\n"
        except Exception as exc:  # surface gateway/key errors to the UI
            yield json.dumps({"type": "error", "message": str(exc)}) + "\n"

    return StreamingResponse(gen(), media_type="application/x-ndjson")


# --- budget: how much of the $25 the key has spent -----------------------
BUDGET_TOTAL = float(os.environ.get("LITELLM_BUDGET_TOTAL", "25"))


def _litellm_root() -> str:
    """The proxy root (management API), i.e. BASE_URL without the /v1 suffix."""
    base = BASE_URL.rstrip("/")
    if base.endswith("/v1"):
        base = base[:-3].rstrip("/")
    return base


def _find_number(obj, target):
    """Depth-first search for the first numeric value under `target`."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == target and isinstance(v, (int, float)):
                return v
            found = _find_number(v, target)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = _find_number(v, target)
            if found is not None:
                return found
    return None


@app.get("/api/budget")
def budget_route():
    key = os.environ.get("LITELLM_API_KEY")
    if not key:
        return {"error": "LITELLM_API_KEY not set"}
    url = _litellm_root() + "/key/info?key=" + urllib.parse.quote(key)
    try:
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
    except Exception as exc:
        return {"error": str(exc)}

    spent = _find_number(data, "spend")
    max_budget = _find_number(data, "max_budget")
    limit = float(max_budget) if max_budget else BUDGET_TOTAL
    return {
        "spent": round(float(spent or 0), 4),
        "limit": limit,
    }


# Serve the page for local dev. On Vercel, public/ is served statically
# (see vercel.json), so this mount is just a convenience and is guarded.
try:
    PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"
    if PUBLIC_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(PUBLIC_DIR), html=True), name="static")
except Exception:
    pass
