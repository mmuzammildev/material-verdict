# Material Verdict

A multi-agent SEC-filing analyst for the SSI Agent-A-Thon. One filing change
goes in; a crew of agents investigates it — **Context → Bear ⇄ Bull → Chair** —
and you watch each agent work and hand off in real time. The chair returns a
1–10 materiality score with reasoning and what to watch next.

Live on your LiteLLM key; falls back to 3 built-in sample cases when offline.

## Run it live (local)

```bash
cp .env.example .env         # paste your Agent-A-Thon LiteLLM key
./run_local.sh               # installs deps + starts the server
# open http://localhost:8000
```

Or by hand:

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn api.index:app --reload --port 8000
```

Type or paste any 10-K/10-Q change, hit **Run Investigation**, and the agents
stream their reasoning into the cards. The badge flips to **LIVE** once real
tokens arrive.

## How it works

| Agent   | Model              | Job                                     |
|---------|--------------------|-----------------------------------------|
| Context | `claude-haiku`     | Extract & classify the change (cheap)   |
| Bear    | `claude-sonnet-5-5`| Argue the change is material            |
| Bull    | `claude-sonnet-5-5`| Argue it's noise, rebut the bear        |
| Chair   | `claude-sonnet-5-5`| Weigh both, issue a 1–10 ruling         |

`api/index.py` runs the crew and **streams** NDJSON events (`start` / `token` /
`end` / `ruling`) so the browser fills each card as the agents think. Haiku does
the cheap step, Sonnet does the reasoning — budget-friendly on the $25 cap.

## Layout

```
ssi-agent-a-thon/
├── api/index.py        FastAPI: the agents + streaming endpoint
├── public/index.html   the war-room UI (light/dark), served statically
├── vercel.json         Vercel: static public/ + Python function for /api
├── requirements.txt
├── run_local.sh
├── main.py             console version (learning spike)
└── examples/pr_warroom.py   a second orchestration pattern
```

## Deploy to Vercel

```bash
npm i -g vercel
vercel                      # first deploy
vercel env add LITELLM_API_KEY     # add your key in the dashboard too
vercel --prod
```

The key lives in Vercel's environment variables — never in the repo.

## Rules this respects

- Key in env only (`.env` is gitignored; Vercel env vars in prod).
- Public / made-up data — samples are fictional companies.
- Agentic, not a single prompt — four roles that hand off, with visible
  orchestration.
