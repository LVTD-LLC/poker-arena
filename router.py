"""Named routes only: zero-price free ones, or cheap paid ones under a price cap.
No model-generated code execution."""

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
# Cheap paid routes for live play, with the lowest reasoning effort each accepts.
PAID = {
    "deepseek/deepseek-v4.1-flash-1214": "none",
    "z-ai/glm-5.3-flash": "low",
    "qwen/qwen3.7-flash": "none",
    "openai/gpt-oss-20b": "low",
    "google/gemma-4-26b-a4b-it": "none",
    "mistralai/mistral-nemo": "none",
}
PAID_PRICE = 0.5  # USD per million tokens, prompt and completion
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


def call(model, prompt):
    """Return (text, cost in USD). Free routes must cost nothing."""
    global last
    if model in PAID:
        effort, price = PAID[model], PAID_PRICE
        limit = 600 if effort == "none" else 1500  # room for forced reasoning
    elif model in MODELS and model.endswith(":free"):
        effort, price, limit = "low", 0, 8192
        time.sleep(max(0, last + 3.2 - time.monotonic()))
        last = time.monotonic()
    else:
        raise ValueError("not an approved route")
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": limit,
        "reasoning": {"effort": effort},
        "usage": {"include": True},
        "provider": {"max_price": {"prompt": price, "completion": price}},
    }
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"],
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=60 if price else 110) as response:
        data = json.load(response)
    text = data["choices"][0]["message"]["content"] or ""
    if price:
        return text, float(data["usage"]["cost"])  # fail closed if unreported
    if data.get("usage", {}).get("cost", 0) != 0:
        raise RuntimeError("unexpected cost")
    return text, 0.0


def parse(raw):
    return json.loads(raw[raw.index("{") : raw.rindex("}") + 1])


def ask(model, prompt):
    if model in PAID:
        raise ValueError("paid routes need a spend budget; use pilot.py")
    return parse(call(model, prompt)[0])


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
