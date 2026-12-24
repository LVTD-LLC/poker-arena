"""Only zero-price, named free routes. No model-generated code execution."""

import json
import os
import time
import urllib.request

MODELS = [
    "google/gemma-4-31b-it:free",
    "liquid/lfm-3-1.7b:free",
    "nvidia/nemotron-3.5-lightning:free",
    "recursive/flint-v1.1:free",
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
    "prime-intellect/intellect-4:free",
    "particle-ai/particle-1:free",
    "google/gemma-4-26b-a4b-it:free",
]
PROMPT = """Design a winning strategy for a no-limit Texas Holdem play-money tournament.
3-5 players, 10000 chips each, blinds 250/500 double every 4 hands, winner takes all.
Return ONLY a JSON object with these numeric keys:
margin: (-0.3 to 0.3) call if equity >= pot odds + margin, else fold. Always check if free.
raise: (0.5 to 3) raise if equity >= raise / active player count.
jam: (0.4 to 1) instead shove if equity >= jam.
bluff: (0 to 0.5) probability of raising below both thresholds.
size: (0.25 to 2) raise increment in pots after calling (at least legal minimum).
position: (0 to 0.2) bonus added to equity when on button.
Equity is sampled vs random hands, incorporating ties. Raise and jam take priority over calling."""
last = 0


def ask(model, prompt):
    global last
    if model not in MODELS or not model.endswith(":free"):
        raise ValueError("not an approved free route")
    time.sleep(max(0, last + 3.2 - time.monotonic()))
    last = time.monotonic()
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 8192,
        "reasoning": {"effort": "low"},
        "provider": {"max_price": {"prompt": 0, "completion": 0}},
    }
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"],
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=110) as response:
        data = json.load(response)
    if data.get("usage", {}).get("cost", 0) != 0:
        raise RuntimeError("unexpected cost")
    raw = data["choices"][0]["message"]["content"] or ""
    return json.loads(raw[raw.index("{") : raw.rindex("}") + 1])


def validate(p):
    bounds = {
        "margin": (-0.3, 0.3),
        "raise": (0.5, 3),
        "jam": (0.4, 1),
        "bluff": (0, 0.5),
        "size": (0.25, 2),
        "position": (0, 0.2),
    }
    if p.keys() != bounds.keys() or not all(
        type(p[k]) in (float, int) and lo <= p[k] <= hi
        for k, (lo, hi) in bounds.items()
    ):
        raise ValueError("invalid strategy")
    return p


if __name__ == "__main__":
    from pathlib import Path

    path = Path("candidates.json")
    found = json.loads(path.read_text()) if path.exists() else {}
    for model in MODELS:
        if model in found:
            continue
        try:
            found[model] = validate(ask(model, PROMPT))
            path.write_text(json.dumps(found, indent=2))
            print(model, found[model], flush=True)
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(model, type(e).__name__, getattr(e, "code", ""), flush=True)
