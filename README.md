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
action history on each decision. No substitutions on failure. Only approved
:free IDs with zero prompt/completion price caps are allowed. Live results
are not mixed into strategy results. No paid or flagship experiment.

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
This command limits the invocation to 20 new requests, not 20 tournaments:

```sh
uv run python pilot.py --games 1000 --policies policies.json --directory live/four --budget 20 > live-results.jsonl
```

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
