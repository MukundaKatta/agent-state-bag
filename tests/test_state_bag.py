"""Tests for agent-state-bag."""

import json
import sys
import os
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

import pytest
from agent_state_bag import StateBag, StateBagError


# ---------------------------------------------------------------------------
# Dict interface
# ---------------------------------------------------------------------------

def test_set_and_get():
    s = StateBag()
    s["key"] = "val"
    assert s["key"] == "val"


def test_get_default():
    s = StateBag()
    assert s.get("missing") is None
    assert s.get("missing", 42) == 42


def test_contains():
    s = StateBag({"a": 1})
    assert "a" in s
    assert "b" not in s


def test_len():
    s = StateBag({"a": 1, "b": 2})
    assert len(s) == 2


def test_del():
    s = StateBag({"a": 1})
    del s["a"]
    assert "a" not in s


def test_pop():
    s = StateBag({"a": 1})
    val = s.pop("a")
    assert val == 1
    assert "a" not in s


def test_pop_default():
    s = StateBag()
    assert s.pop("missing", 99) == 99


def test_update():
    s = StateBag({"a": 1})
    s.update({"b": 2, "c": 3})
    assert s["b"] == 2
    assert s["c"] == 3


def test_clear():
    s = StateBag({"a": 1, "b": 2})
    s.clear()
    assert len(s) == 0


def test_keys_values_items():
    s = StateBag({"a": 1, "b": 2})
    assert set(s.keys()) == {"a", "b"}
    assert set(s.values()) == {1, 2}
    assert set(s.items()) == {("a", 1), ("b", 2)}


def test_initial_values():
    s = StateBag({"turn": 0, "cost": 0.0})
    assert s["turn"] == 0
    assert s["cost"] == 0.0


def test_set_method():
    s = StateBag()
    s.set("x", 10)
    assert s["x"] == 10


# ---------------------------------------------------------------------------
# Numeric helpers
# ---------------------------------------------------------------------------

def test_increment_from_zero():
    s = StateBag()
    s.increment("count")
    assert s["count"] == 1


def test_increment_by_value():
    s = StateBag({"n": 5})
    s.increment("n", 3)
    assert s["n"] == 8


def test_increment_missing_key():
    s = StateBag()
    result = s.increment("x")
    assert result == 1


def test_increment_returns_new_value():
    s = StateBag({"n": 0})
    result = s.increment("n", 5)
    assert result == 5


def test_decrement():
    s = StateBag({"n": 10})
    s.decrement("n", 3)
    assert s["n"] == 7


def test_increment_float():
    s = StateBag({"cost": 0.0})
    s.increment("cost", 0.05)
    assert s["cost"] == pytest.approx(0.05)


# ---------------------------------------------------------------------------
# Snapshot / diff / merge / reset_to
# ---------------------------------------------------------------------------

def test_snapshot_is_copy():
    s = StateBag({"x": [1, 2, 3]})
    snap = s.snapshot()
    s["x"].append(4)
    assert snap["x"] == [1, 2, 3]  # unaffected


def test_diff_no_changes():
    s = StateBag({"a": 1})
    snap = s.snapshot()
    assert s.diff(snap) == {}


def test_diff_changed_key():
    s = StateBag({"a": 1})
    snap = s.snapshot()
    s["a"] = 2
    diff = s.diff(snap)
    assert "a" in diff
    assert diff["a"] == (1, 2)


def test_diff_added_key():
    s = StateBag({"a": 1})
    snap = s.snapshot()
    s["b"] = 99
    diff = s.diff(snap)
    assert diff["b"] == (None, 99)


def test_diff_removed_key():
    s = StateBag({"a": 1, "b": 2})
    snap = s.snapshot()
    del s["b"]
    diff = s.diff(snap)
    assert diff["b"] == (2, None)


def test_merge():
    s = StateBag({"a": 1})
    s.merge({"b": 2, "a": 99})
    assert s["b"] == 2
    assert s["a"] == 99  # merge wins on conflict


def test_merge_is_deep_copy():
    s = StateBag()
    other = {"list": [1, 2]}
    s.merge(other)
    other["list"].append(3)
    assert s["list"] == [1, 2]  # not affected


def test_reset_to():
    s = StateBag({"a": 1})
    snap = s.snapshot()
    s["a"] = 99
    s.reset_to(snap)
    assert s["a"] == 1


# ---------------------------------------------------------------------------
# Turn history
# ---------------------------------------------------------------------------

def test_push_turn_saves_snapshot():
    s = StateBag({"turn": 0})
    s.push_turn()
    s["turn"] = 1
    s.push_turn()
    assert s.turn_count == 2


def test_history_is_copies():
    s = StateBag({"x": [1]})
    s.push_turn()
    s["x"].append(2)
    assert s.history[0]["x"] == [1]


def test_last_snapshot():
    s = StateBag({"n": 5})
    s.push_turn()
    s["n"] = 10
    snap = s.last_snapshot()
    assert snap["n"] == 5


def test_last_snapshot_none_when_empty():
    s = StateBag()
    assert s.last_snapshot() is None


def test_turn_count_zero_initially():
    s = StateBag()
    assert s.turn_count == 0


def test_clear_history():
    s = StateBag({"a": 1})
    s.push_turn()
    s.clear_history()
    assert s.turn_count == 0
    assert s.history == []


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------

def test_to_json_and_from_json():
    s = StateBag({"a": 1, "b": [1, 2]})
    text = s.to_json()
    s2 = StateBag.from_json(text)
    assert s2["a"] == 1
    assert s2["b"] == [1, 2]


def test_from_json_invalid_raises():
    with pytest.raises(StateBagError, match="invalid JSON"):
        StateBag.from_json("not json")


def test_from_json_non_dict_raises():
    with pytest.raises(StateBagError, match="dict"):
        StateBag.from_json("[1, 2, 3]")


def test_save_and_load():
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        path = f.name
    try:
        s = StateBag({"x": 42})
        s.save(path)
        s2 = StateBag.load(path)
        assert s2["x"] == 42
    finally:
        Path(path).unlink(missing_ok=True)


def test_load_missing_file_raises():
    with pytest.raises(StateBagError, match="not found"):
        StateBag.load("/tmp/__no_such_state__.json")


def test_to_dict():
    s = StateBag({"a": 1})
    d = s.to_dict()
    assert d == {"a": 1}
    d["a"] = 99
    assert s["a"] == 1  # to_dict returns a copy
