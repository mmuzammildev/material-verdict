#!/usr/bin/env bash
# Start the Delta War-Room locally with live agents.
set -e
cd "$(dirname "$0")"

# use the existing venv if present, else create one
if [ -d "venv" ]; then source venv/bin/activate
else python3 -m venv venv && source venv/bin/activate; fi

pip install -q -r requirements.txt

if [ ! -f .env ]; then
  echo "No .env found — copy .env.example to .env and add your LiteLLM key first."
  exit 1
fi

echo "Delta War-Room → http://localhost:8000"
uvicorn api.index:app --reload --port 8000
