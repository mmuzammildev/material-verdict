"""
PR Crisis War-Room — a SECOND orchestration shape for the Agent-A-Thon.

The Delta War-Room runs agents in sequence (bear -> bull -> chair).
This one runs them in PARALLEL and fans in: three critics hit a draft
statement independently, then an editor merges their critiques into a
rewrite. Same gateway, different topology.

    Legal critic  ┐
    Brand critic  ├─>  Editor  ->  rewritten statement + risk summary
    Journalist    ┘

Run it two ways:
    python3 pr_warroom.py --demo     # mock responses, no key, no network
    python3 pr_warroom.py            # real agents via the LiteLLM gateway

The --demo mode exists so you can see the flow (and show a judge the flow)
without spending budget. Swap to real mode once your key is in .env.
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap
from concurrent.futures import ThreadPoolExecutor

# --- Models (same gateway as the deck) ------------------------------------
HAIKU = os.environ.get("LITELLM_HAIKU_MODEL", "claude-haiku")
SONNET = os.environ.get("LITELLM_SONNET_MODEL", "claude-sonnet-5-5")

# --- Synthetic input: a made-up company's draft statement -----------------
DRAFT_STATEMENT = textwrap.dedent(
    """
    Nimbus Logistics (fictional) — draft public statement

    "We are aware that some customer shipment data may have been accessed by
    an unauthorized party last week. We take security very seriously and have
    engaged experts. There is no evidence that most customers were affected.
    We apologize for any inconvenience and consider the matter resolved."
    """
).strip()

# --- The critics: each is a role + a prompt -------------------------------
CRITICS = {
    "LEGAL RISK": (
        "You are a cautious general counsel. In 3 sentences, flag the legal "
        "exposure in this draft statement: admissions, vague claims you can't "
        "defend, and anything that invites a lawsuit or regulator attention."
    ),
    "BRAND TONE": (
        "You are a head of brand. In 3 sentences, critique the tone: where it "
        "sounds dismissive, corporate, or like it's minimizing harm to the "
        "people affected."
    ),
    "SKEPTICAL JOURNALIST": (
        "You are a skeptical tech reporter. In 2 sentences, write the gotcha "
        "HEADLINE this statement would trigger, then the one question you'd "
        "ask that the company can't easily answer."
    ),
}

EDITOR_PROMPT = (
    "You are the communications lead. Three critics reviewed a draft crisis "
    "statement. Using their notes, output exactly:\n"
    "REWRITE: <a 3-4 sentence statement that fixes their concerns>\n"
    "FIXED: <bullet list of what you changed and why>"
)


# ==========================================================================
#  Real mode — calls the gateway
# ==========================================================================
def real_call(model: str, system: str, user: str, max_tokens: int = 350) -> str:
    from openai import OpenAI  # imported only when actually calling out

    api_key = os.environ.get("LITELLM_API_KEY")
    if not api_key:
        sys.exit("No LITELLM_API_KEY. Run with --demo, or put your key in .env.")
    base_url = os.environ.get(
        "LITELLM_BASE_URL",
        "https://apissidevbuddy-qa.ssidecisions.com/litellm/v1",
    )
    client = OpenAI(api_key=api_key, base_url=base_url)
    resp = client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return resp.choices[0].message.content.strip()


# ==========================================================================
#  Demo mode — canned responses so the flow runs anywhere
# ==========================================================================
def demo_call(model: str, system: str, user: str, max_tokens: int = 350) -> str:
    if "general counsel" in system:
        return (
            "Saying data 'may have been accessed' while also calling the matter "
            "'resolved' is contradictory and hard to defend. 'No evidence that "
            "most customers were affected' implies some were — an admission "
            "without the facts to back a number. Declaring it resolved could "
            "mislead regulators if the investigation is ongoing."
        )
    if "head of brand" in system:
        return (
            "'We take security very seriously' is the exact boilerplate readers "
            "have learned to distrust. 'Any inconvenience' frames a data breach "
            "as a minor annoyance, which reads as dismissive. Calling it "
            "'resolved' prioritizes closing the story over the affected people."
        )
    if "skeptical tech reporter" in system:
        return (
            "HEADLINE: 'Nimbus Calls Breach \"Resolved\" While Admitting It "
            "Still Doesn't Know Who Was Hit.' QUESTION: How many customers' "
            "records were accessed, and when were they notified?"
        )
    # editor
    return (
        "REWRITE: On [date] we detected that an unauthorized party accessed a "
        "subset of customer shipment data. We have contained the incident, "
        "notified affected customers directly, and brought in outside security "
        "experts; our investigation is ongoing. We are sorry — this fell short "
        "of the protection you trust us with, and we'll share findings as we "
        "confirm them.\n"
        "FIXED:\n"
        "- Removed 'resolved' — the investigation is still open.\n"
        "- Dropped 'take security seriously' boilerplate for a concrete action.\n"
        "- Replaced 'any inconvenience' with a direct apology for the harm.\n"
        "- Committed to notifying affected customers and sharing findings."
    )


# ==========================================================================
#  Orchestrator
# ==========================================================================
def run(demo: bool) -> None:
    call = demo_call if demo else real_call
    mode = "DEMO (mock)" if demo else "LIVE (gateway)"

    print(f"\nPR CRISIS WAR-ROOM  ·  {mode}")
    print("=" * 70)
    print(DRAFT_STATEMENT)

    # --- Fan-out: run the three critics in parallel -----------------------
    print("\n--- critics reviewing in parallel ---")

    def review(item):
        name, prompt = item
        return name, call(SONNET, prompt, DRAFT_STATEMENT)

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = dict(pool.map(review, CRITICS.items()))

    notes_blob = ""
    for name in CRITICS:  # stable print order
        print(f"\n[{name}]")
        print(results[name])
        notes_blob += f"\n[{name}]\n{results[name]}\n"

    # --- Fan-in: editor merges every critique -----------------------------
    print("\n" + "=" * 70)
    print("[EDITOR  ·  merging the critiques]")
    print("=" * 70)
    editor_input = f"DRAFT:\n{DRAFT_STATEMENT}\n\nCRITIC NOTES:{notes_blob}"
    print(call(SONNET, EDITOR_PROMPT, editor_input, max_tokens=500))


def main() -> None:
    parser = argparse.ArgumentParser(description="PR Crisis War-Room")
    parser.add_argument(
        "--demo", action="store_true", help="Run with mock responses (no key)."
    )
    args = parser.parse_args()
    run(demo=args.demo)


if __name__ == "__main__":
    main()
