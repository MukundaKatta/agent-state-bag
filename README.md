# agent-state-bag

Lightweight key-value state store for LLM agent loops — snapshot, diff, merge, persist.

Zero dependencies. Python 3.10+. MIT.

## Install

```bash
pip install agent-state-bag
```

## Usage

```python
from agent_state_bag import StateBag

state = StateBag({
    "turn": 0,
    "cost_usd": 0.0,
    "messages": [],
    "sub_tasks_done": [],
})

for turn in range(1, 50):
    state["turn"] = turn
    state.increment("cost_usd", 0.05)

    # Snapshot before this turn
    state.push_turn()

    response = call_llm(state["messages"])
    state["messages"].append({"role": "assistant", "content": response.text})
```

## Features

### Snapshot and diff

```python
snap = state.snapshot()
state["x"] = 99
diff = state.diff(snap)
# {"x": (old_value, 99)}
```

### Numeric helpers

```python
state.increment("turn")          # += 1
state.increment("cost_usd", 0.05)
state.decrement("retries_left")
```

### Turn history

```python
state.push_turn()    # saves current snapshot to history
state.turn_count     # how many turns saved
state.last_snapshot()  # most recent saved snapshot
```

### Persist to disk

```python
state.save("state.json")
state2 = StateBag.load("state.json")
```

### Reset from snapshot

```python
snap = state.snapshot()
# ...mutate state...
state.reset_to(snap)   # revert
```

### Merge another dict

```python
state.merge({"new_key": "val"})  # other wins on conflict; deep-copied
```

`merge` deep-copies the incoming values, so later mutations of the source dict
won't leak into the bag. Use `update` instead if you want a plain, shallow
`dict.update` (values stored by reference):

```python
state.update({"new_key": "val"})  # shallow; other wins on conflict
```

## API

```python
class StateBag:
    def __init__(self, initial=None): ...

    # Dict interface
    def __getitem__, __setitem__, __delitem__, __contains__, __len__
    def get(key, default=None)
    def set(key, value)
    def pop(key, *default)
    def update(other)
    def clear()
    def keys(), values(), items()

    # Numeric
    def increment(key, by=1) -> value
    def decrement(key, by=1) -> value

    # Snapshot/diff/merge
    def snapshot() -> dict
    def diff(other: dict) -> dict  # {key: (old, new)}
    def merge(other: dict)
    def reset_to(snapshot: dict)

    # Turn history
    def push_turn()
    def history -> list[dict]
    def turn_count -> int
    def last_snapshot() -> dict | None
    def clear_history()

    # Serialization
    def to_dict() -> dict
    def to_json() -> str
    def save(path)
    @classmethod from_json(text) -> StateBag
    @classmethod load(path) -> StateBag
```

## Development

The test suite uses only the Python standard library (`unittest`) — no
third-party dependencies are required to run it:

```bash
python3 -m unittest discover -s tests
```

CI runs the same suite across Python 3.10–3.13 on every push and pull request
(see `.github/workflows/ci.yml`).

## License

MIT
