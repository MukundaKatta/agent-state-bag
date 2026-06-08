"""Lightweight key-value state bag for agent loop turns."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any


class StateBagError(Exception):
    """Raised on state bag errors."""


# ---------------------------------------------------------------------------
# StateBag
# ---------------------------------------------------------------------------

class StateBag:
    """A typed key-value store for carrying state across agent turns.

    Supports snapshots, diff, merge, JSONL persistence, and turn history.

    Usage::

        state = StateBag()
        state["turn"] = 1
        state["messages"] = []
        state.increment("turn")

        # Snapshot before mutating
        snap = state.snapshot()
        state["messages"].append({"role": "user", "content": "hello"})

        # Diff
        changes = state.diff(snap)
    """

    def __init__(self, initial: dict[str, Any] | None = None) -> None:
        self._store: dict[str, Any] = dict(initial or {})
        self._history: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Dict interface
    # ------------------------------------------------------------------

    def __getitem__(self, key: str) -> Any:
        return self._store[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self._store[key] = value

    def __delitem__(self, key: str) -> None:
        del self._store[key]

    def __contains__(self, key: object) -> bool:
        return key in self._store

    def __len__(self) -> int:
        return len(self._store)

    def __repr__(self) -> str:
        return f"StateBag({self._store!r})"

    def get(self, key: str, default: Any = None) -> Any:
        """Return the value for ``key`` if present, else ``default``."""
        return self._store.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """Set ``key`` to ``value`` (method form of ``state[key] = value``)."""
        self._store[key] = value

    def pop(self, key: str, *args: Any) -> Any:
        """Remove ``key`` and return its value.

        Accepts an optional default (like ``dict.pop``); raises ``KeyError``
        if ``key`` is missing and no default is given.
        """
        return self._store.pop(key, *args)

    def keys(self):
        """Return a view of the state's keys."""
        return self._store.keys()

    def values(self):
        """Return a view of the state's values."""
        return self._store.values()

    def items(self):
        """Return a view of the state's ``(key, value)`` pairs."""
        return self._store.items()

    def update(self, other: dict[str, Any]) -> None:
        """Shallow-update the state from ``other`` (``other`` wins on conflict).

        Unlike :meth:`merge`, values are inserted by reference, not deep-copied.
        """
        self._store.update(other)

    def clear(self) -> None:
        """Remove all keys."""
        self._store.clear()

    # ------------------------------------------------------------------
    # Numeric helpers
    # ------------------------------------------------------------------

    def increment(self, key: str, by: int | float = 1) -> int | float:
        """Increment a numeric key by `by` (default 1). Initializes to 0 if missing."""
        current = self._store.get(key, 0)
        new_val = current + by
        self._store[key] = new_val
        return new_val

    def decrement(self, key: str, by: int | float = 1) -> int | float:
        """Decrement a numeric key by `by` (default 1). Initializes to 0 if missing."""
        return self.increment(key, -by)

    # ------------------------------------------------------------------
    # Snapshot / diff / merge
    # ------------------------------------------------------------------

    def snapshot(self) -> dict[str, Any]:
        """Return a deep copy of the current state."""
        return deepcopy(self._store)

    def diff(self, other: dict[str, Any]) -> dict[str, Any]:
        """Return keys that differ between current state and `other` snapshot.

        Returns a dict of {key: (old_value, new_value)} for changed keys,
        {key: (None, new_value)} for added keys, and
        {key: (old_value, None)} for removed keys.
        """
        result: dict[str, Any] = {}
        all_keys = set(self._store) | set(other)
        for key in all_keys:
            old = other.get(key)
            new = self._store.get(key)
            if old != new:
                result[key] = (old, new)
        return result

    def merge(self, other: dict[str, Any]) -> None:
        """Merge another dict into this state (other wins on conflict)."""
        self._store.update(deepcopy(other))

    def reset_to(self, snapshot: dict[str, Any]) -> None:
        """Restore state from a snapshot."""
        self._store = deepcopy(snapshot)

    # ------------------------------------------------------------------
    # Turn history
    # ------------------------------------------------------------------

    def push_turn(self) -> None:
        """Save the current state snapshot to turn history."""
        self._history.append(self.snapshot())

    @property
    def history(self) -> list[dict[str, Any]]:
        """All saved turn snapshots (oldest first)."""
        return list(self._history)

    @property
    def turn_count(self) -> int:
        """Number of turns saved to history."""
        return len(self._history)

    def last_snapshot(self) -> dict[str, Any] | None:
        """The most recent turn snapshot, or None."""
        return deepcopy(self._history[-1]) if self._history else None

    def clear_history(self) -> None:
        """Clear the turn history."""
        self._history.clear()

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Return a serializable copy of the current state."""
        return self.snapshot()

    def to_json(self) -> str:
        """Serialize current state to a JSON string."""
        return json.dumps(self._store)

    @classmethod
    def from_json(cls, text: str) -> "StateBag":
        """Create a StateBag from a JSON string."""
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise StateBagError(f"invalid JSON: {e}") from e
        if not isinstance(data, dict):
            raise StateBagError("JSON must decode to a dict")
        return cls(data)

    def save(self, path: str | Path) -> None:
        """Write current state to a JSON file."""
        Path(path).write_text(self.to_json(), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "StateBag":
        """Load state from a JSON file."""
        p = Path(path)
        if not p.exists():
            raise StateBagError(f"state file not found: {p}")
        try:
            return cls.from_json(p.read_text(encoding="utf-8"))
        except StateBagError:
            raise
        except Exception as e:
            raise StateBagError(f"failed to load {p}: {e}") from e
