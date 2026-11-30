# Submission — Material Verdict

## Short summary (paste into the portal's Summary field)

**Material Verdict** turns a single SEC filing change into a materiality call you
can trust. Paste the before/after of a filing passage (a 10-K/10-Q risk factor,
a liquidity note) and a crew of agents investigates it live: **The Reader**
(Haiku) summarizes what changed, then **The Skeptic** and **The Optimist**
(Sonnet) argue opposite sides — material vs. routine — and **The Judge** weighs
both and issues a 1–10 materiality score, a plain-English verdict, and what to
watch next. You watch every agent think and hand off in real time. It's a
genuine multi-agent system (not one prompt), uses only public or fictional
data, and runs on SSI's LiteLLM gateway with a live budget meter.

## Submission form — three fields

- **GitHub repo URL:** <paste after you push>
- **Live URL:** <paste after Vercel deploy>
- **Short summary:** the paragraph above.

## Deploy checklist (Vercel)

1. Push to a **public** GitHub repo (`.env` is gitignored — your key never ships).
2. Import the repo in Vercel (or `vercel` CLI).
3. **Add the env var** in Vercel → Settings → Environment Variables:
   `LITELLM_API_KEY = <your key>`  (and optionally `LITELLM_BASE_URL`,
   `LITELLM_SONNET_MODEL`, `LITELLM_HAIKU_MODEL` if they differ from defaults).
4. **IMPORTANT — raise the function timeout.** A multi-agent run takes ~15–25s,
   but Vercel's default function limit is 10s, which would cut it off. In
   Vercel → Settings → Functions, set **Max Duration to 60s** (Hobby max).
5. Deploy, open the live URL, and run one investigation (Live mode).
6. If the agents stream progressively — great. If they appear all at once after
   a pause, that's Vercel buffering the stream; the result is still correct, the
   effect just isn't live. Either way it works end to end.

## Before judging

- The **Bed Bath & Beyond** example's "this quarter" line is verbatim; the
  **Chegg** text and BBBY's "prior" line are representative — paste exact EDGAR
  wording if you want them 100% verbatim.
- Keep the app live (don't stop the deploy) through the judging window.
- Your latest submission is the one evaluated, so you can resubmit after fixes.

## Checks it passes

Agentic (4 roles, real handoffs, not one prompt) · public/fictional data only ·
key in env, never in the repo · public GitHub repo matching the app · live on a
public Vercel URL · works end to end.
