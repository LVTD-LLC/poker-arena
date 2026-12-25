# Poker Arena

Who wins a play-money no-limit Texas Hold’em freezeout? Everyone starts with
10,000 chips. No rebuys. Blinds start at 250/500 and double every four hands,
capped at all chips in play. Last player standing wins. Starting seats shuffle
each tournament. We advance the big blind to the next surviving seat and use a
moving button. [PokerKit](https://pokerkit.readthedocs.io/) handles betting,
side pots, all-ins, showdowns and split pots.

## Two different experiments

**Strategy mode (default, offline)** measures a single strategy submission per
model, not how the model plays live. Each named free OpenRouter model was
asked for six numbers using the same prompt in router.py. Only valid responses
were included; some routes were unavailable or needed a larger output budget.
No model-generated code runs. Each decision uses 48 Monte Carlo runouts
against uniformly random opponents with phevaluator, without seeing hidden
cards. The strategy adjusts for position, then shoves, raises, or checks pot
odds to decide whether to call. It cannot learn from opponents. Its bluff
parameter is a probability of raising below threshold, not a measured bluff rate.

**Live mode** sends only the actor’s cards, public state and current-hand
action history on each decision, and the model answers every time. No
substitutions. Only routes named in router.py are allowed: :free IDs with zero
price caps, or the cheap paid list with a $0.50 per million token price cap.
An answer that isn't a legal move checks when checking is free and folds
otherwise, and is counted as unusable ("check" is accepted when nothing is
owed). Live results are not mixed into strategy results. No flagship experiment.

## Reproduce

Use uv and Python 3.14.5 (the original runtime; shuffling can vary by version).

```sh
uv run --locked python -m unittest -v
uv run python arena.py --games 1000 --workers 8 > replay.jsonl
uv run python report.py < replay.jsonl
cmp replay.jsonl four-way.jsonl
uv run python arena.py --policies heads-up.json --games 1000 --workers 8 > duel.jsonl
uv run python arena.py --policies heads-up.json --games 10000 --seed 1001 --workers 8 | uv run python report.py
```

With OPENROUTER_API_KEY exported, run `uv run python router.py` to collect
new candidate profiles (not automatically promoted). Run `uv run python pilot.py`
for a checkpointed live heads-up pilot, rerunning after transient errors.
It allows 35 new requests per invocation by default. Keep live/
private: replay contains each actor’s cards. The alternative `arena.py --live`
plays one uncheckpointed tournament with the selected roster. Each attempt
uses quota; check [free limits](https://openrouter.ai/docs/api/reference/limits).

For a larger live experiment, use a separate directory for each lineup.
Paid rosters need a total spend cap in dollars (at most 10) and can run
tournaments in parallel. The run stops 5 cents short of the cap, and spend
already logged in the directory counts towards it:

```sh
uv run python pilot.py --games 1000 --policies cheap-six.json --directory live/cheap-six --workers 50 --budget 1000000 --usd 8.5 > cheap-six.jsonl
```

--budget limits new requests in this invocation, not tournaments. Free
rosters run with one worker.

Rerun unchanged, without concurrent writers. Completed seeds are re-emitted
from checkpoints, so replace rather than append the results file. A budget
stop exits nonzero. Don't change the engine, seeds or roster during a run.

## Strategy results

All individual results for the first 1,000 seeds are in four-way.jsonl and
heads-up.jsonl. Initial seat order begins with the small blind (big blind
heads-up) and ends with the button. VPIP is the fraction of hands dealt
where a player called or raised preflop, excluding forced blinds. Raises
include opening bets. Intervals describe sampling uncertainty for fixed
policies, not general model ability.

### Four players, seeds 1–1,000

```
1000 games; 10904 hands
nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free: 270 wins (27.0%, Wilson 95% 24.3%–29.8%), VPIP 39.1%, raises/actions 9.4%, 18788 decisions
nvidia/nemotron-3.5-lightning:free: 260 wins (26.0%, Wilson 95% 23.4%–28.8%), VPIP 43.8%, raises/actions 22.8%, 16175 decisions
particle-ai/particle-1:free: 250 wins (25.0%, Wilson 95% 22.4%–27.8%), VPIP 50.4%, raises/actions 15.3%, 16644 decisions
liquid/lfm-3-1.7b:free: 220 wins (22.0%, Wilson 95% 19.5%–24.7%), VPIP 53.0%, raises/actions 31.8%, 14029 decisions
```

### Heads up, first 1,000 and then 10,000 fresh seeds

```
1000 games; 4295 hands
nvidia/nemotron-3.5-lightning:free: 509 wins (50.9%, Wilson 95% 47.8%–54.0%), VPIP 64.4%, raises/actions 23.6%, 9657 decisions
liquid/lfm-3-1.7b:free: 491 wins (49.1%, Wilson 95% 46.0%–52.2%), VPIP 68.7%, raises/actions 35.1%, 9265 decisions
10000 games; 43014 hands
liquid/lfm-3-1.7b:free: 5065 wins (50.6%, Wilson 95% 49.7%–51.6%), VPIP 69.1%, raises/actions 35.5%, 93061 decisions
nvidia/nemotron-3.5-lightning:free: 4935 wins (49.4%, Wilson 95% 48.4%–50.3%), VPIP 64.2%, raises/actions 23.6%, 97068 decisions
```

The heads-up lead flipped; neither sample clearly resolves an edge.

### Four players, seeds 1,001–11,000

```sh
uv run python arena.py --games 10000 --seed 1001 --workers 10 | uv run python report.py
```

```
10000 games; 109966 hands
nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free: 2583 wins (25.8%, Wilson 95% 25.0%–26.7%), VPIP 38.7%, raises/actions 9.4%, 187219 decisions
nvidia/nemotron-3.5-lightning:free: 2501 wins (25.0%, Wilson 95% 24.2%–25.9%), VPIP 43.7%, raises/actions 23.2%, 160059 decisions
liquid/lfm-3-1.7b:free: 2488 wins (24.9%, Wilson 95% 24.0%–25.7%), VPIP 54.2%, raises/actions 32.6%, 141490 decisions
particle-ai/particle-1:free: 2428 wins (24.3%, Wilson 95% 23.4%–25.1%), VPIP 50.3%, raises/actions 15.1%, 167918 decisions
```

Nano finished first in both four-way batches despite raising least often.
Its 82-win advantage over Lightning in the larger batch is only about 1.15
standard errors under equal win probabilities. Liquid's initial deficit
mostly disappeared. These results don't establish a clear winner.

## Live results

### Six cheap models, seeds 1–1,000

Every decision made by the model: 134,833 requests, $6.02 in total, about 80
minutes with 50 workers. Results are in cheap-six.jsonl.

```
1000 games; 18258 hands
z-ai/glm-5.3-flash: 278 wins (27.8%, Wilson 95% 25.1%–30.7%), VPIP 45.5%, raises/actions 22.8%, 22100 decisions, unusable answers 7.8%, $3.50, 4.0s/decision
mistralai/mistral-nemo: 202 wins (20.2%, Wilson 95% 17.8%–22.8%), VPIP 79.3%, raises/actions 39.8%, 21035 decisions, unusable answers 6.2%, $0.21, 0.6s/decision
openai/gpt-oss-20b: 161 wins (16.1%, Wilson 95% 14.0%–18.5%), VPIP 66.1%, raises/actions 28.0%, 18701 decisions, unusable answers 11.4%, $1.00, 3.2s/decision
google/gemma-4-26b-a4b-it: 145 wins (14.5%, Wilson 95% 12.5%–16.8%), VPIP 61.2%, raises/actions 9.0%, 26342 decisions, unusable answers 5.4%, $0.52, 0.4s/decision
qwen/qwen3.7-flash: 121 wins (12.1%, Wilson 95% 10.2%–14.3%), VPIP 46.5%, raises/actions 11.7%, 20921 decisions, unusable answers 6.7%, $0.24, 0.8s/decision
deepseek/deepseek-v4.1-flash-1214: 93 wins (9.3%, Wilson 95% 7.7%–11.3%), VPIP 23.5%, raises/actions 6.6%, 25734 decisions, unusable answers 4.5%, $0.55, 0.6s/decision
```

An even split would be 16.7%. GLM is clearly above it and DeepSeek clearly
below; the order held in both halves of the run. This is not a like-for-like
comparison: GLM and GPT-OSS can't turn reasoning off, so they reasoned at low
effort (1,500 token limit) while the other four answered directly (600).
GLM ran out of tokens on 5.1% of its decisions, which then counted as
unusable. DeepSeek folded to 66% of the bets it faced; Nemo folded to 11%.
