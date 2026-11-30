"""
Delta War-Room — a minimal multi-agent spike for the SSI Agent-A-Thon.

The point of this file is to SHOW the orchestration pattern you'll need:
three agents with distinct jobs that hand work to each other, powered by
the Agent-A-Thon LiteLLM gateway (which speaks the OpenAI API).

Flow (one filing change in -> a ruling out):
    1. Context agent   (Haiku, cheap)  -> extracts & classifies the change
    2. Bear agent      (Sonnet)        -> argues the change is MATERIAL
    3. Bull agent      (Sonnet)        -> argues the change is NOISE
    4. Chair agent     (Sonnet)        -> reads both, rules with a 1-10 score

This is the upgrade over a single gpt-4o-mini "score this" call: instead of
one model guessing a number, a crew investigates and argues, and you can
watch every handoff. That visible orchestration is what the rubric rewards.

Run:
    pip install -r requirements.txt
    cp .env.example .env    # then paste your LiteLLM key into .env
    python main.py                      # uses the built-in sample delta
    python main.py --file my_delta.txt  # or pass your own changed text
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# --- Gateway config (from the kickoff deck) -------------------------------
# Never hardcode the key. It lives in .env / environment variables only.
BASE_URL = os.environ.get(
    "LITELLM_BASE_URL",
    "https://apissidevbuddy-qa.ssidecisions.com/litellm/v1",
)
API_KEY = os.environ.get("LITELLM_API_KEY")

# Model routing: cheap model for the mechanical step, strong model to reason.
HAIKU = os.environ.get("LITELLM_HAIKU_MODEL", "claude-haiku")
SONNET = os.environ.get("LITELLM_SONNET_MODEL", "claude-sonnet-5-5")

if not API_KEY:
    sys.exit(
        "No LITELLM_API_KEY found.\n"
        "  1. cp .env.example .env\n"
        "  2. paste your Agent-A-Thon key into .env\n"
        "  3. run again."
    )

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)


# --- A tiny synthetic sample so it runs with zero setup -------------------
# Made-up company + made-up filing change => safe public/synthetic data.
SAMPLE_DELTA = textwrap.dedent(
    """
    Company: Nimbus Logistics Inc. (fictional)  |  Filing: 10-K, Risk Factors

    PRIOR YEAR:
      "We rely on a limited number of third-party carriers. The loss of one
       or more carriers could increase our costs."

    THIS YEAR:
      "We rely on a single third-party carrier for approximately 70% of our
       freight volume. We do not have a long-term contract with this carrier,
       and the loss of this relationship would have a material adverse effect
       on our operations until alternative capacity is secured, which could
       take several quarters."
    """
).strip()


# --- The LLM helper: one function every agent calls -----------------------
def call(model: str, system: str, user: str, max_tokens: int = 600) -> str:
    """Single chat completion against the LiteLLM gateway."""
    resp = client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return resp.choices[0].message.content.strip()


# --- The agents: each is just a role + a model ----------------------------
def context_agent(delta: str) -> str:
    """Cheap, mechanical step: what changed and where it sits."""
    system = (
        "You are a filings analyst. In 3-4 bullet points, state plainly: "
        "what section this is, what concretely changed between the two "
        "versions, and whether the language got stronger or weaker. "
        "No opinion on materiality yet."
    )
    return call(HAIKU, system, delta, max_tokens=300)


def bear_agent(delta: str, context: str) -> str:
    """Argues the change is a material red flag."""
    system = (
        "You are the BEAR on an investment committee. Argue, in 4-6 sentences, "
        "why THIS filing change is material and concerning for investors. "
        "Be specific and cite the exact wording. Do not hedge."
    )
    user = f"CHANGE:\n{delta}\n\nCONTEXT:\n{context}"
    return call(SONNET, system, user)


def bull_agent(delta: str, context: str, bear_case: str) -> str:
    """Argues the change is boilerplate / noise, rebutting the bear."""
    system = (
        "You are the BULL on an investment committee. The bear just argued "
        "this change is alarming. Argue, in 4-6 sentences, why it is routine "
        "disclosure or over-read, and rebut the bear's strongest point. "
        "Be specific; do not hedge."
    )
    user = f"CHANGE:\n{delta}\n\nCONTEXT:\n{context}\n\nBEAR'S CASE:\n{bear_case}"
    return call(SONNET, system, user)


def chair_agent(delta: str, bear_case: str, bull_case: str) -> str:
    """Weighs both sides and issues the ruling."""
    system = (
        "You are the CHAIR of the committee. You have heard the bear and the "
        "bull. Issue a ruling in exactly this format:\n"
        "MATERIALITY: <1-10>\n"
        "VERDICT: <one line>\n"
        "WHY: <2-3 sentences weighing both sides>\n"
        "WATCH NEXT: <one concrete thing an analyst should track>"
    )
    user = f"CHANGE:\n{delta}\n\nBEAR:\n{bear_case}\n\nBULL:\n{bull_case}"
    return call(SONNET, system, user)


# --- Orchestrator: runs the crew and prints every handoff -----------------
def banner(label: str, model: str) -> None:
    print("\n" + "=" * 68)
    print(f"  {label}   [{model}]")
    print("=" * 68)


def run(delta: str) -> None:
    print("\nDELTA WAR-ROOM  ·  one filing change, three agents, one ruling")
    print("-" * 68)
    print(delta)

    banner("1 · CONTEXT AGENT  (extract & classify)", HAIKU)
    context = context_agent(delta)
    print(context)

    banner("2 · BEAR AGENT  (this is material)", SONNET)
    bear_case = bear_agent(delta, context)
    print(bear_case)

    banner("3 · BULL AGENT  (this is noise)", SONNET)
    bull_case = bull_agent(delta, context, bear_case)
    print(bull_case)

    banner("4 · CHAIR AGENT  (the ruling)", SONNET)
    ruling = chair_agent(delta, bear_case, bull_case)
    print(ruling)
    print("\n" + "-" * 68)
    print("That's the orchestration. Next: stream this to a web UI on Vercel.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Delta War-Room spike")
    parser.add_argument(
        "--file",
        help="Path to a text file with your own filing change (optional).",
    )
    args = parser.parse_args()

    if args.file:
        with open(args.file, "r", encoding="utf-8") as fh:
            delta = fh.read().strip()
    else:
        delta = SAMPLE_DELTA

    run(delta)


if __name__ == "__main__":
    main()
