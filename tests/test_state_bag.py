"""Tests for agent-state-bag.

These tests use only the Python standard library (``unittest``) so they run
without any third-party dependencies::

    python3 -m unittest discover -s tests
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

# Make the package importable from src/ without an editable install.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from agent_state_bag import StateBag, StateBagError  # noqa: E402


# ---------------------------------------------------------------------------
# Dict interface
# ---------------------------------------------------------------------------

class DictInterfaceTests(unittest.TestCase):
    def test_set_and_get(self):
        s = StateBag()
        s["key"] = "val"
        self.assertEqual(s["key"], "val")

    def test_get_default(self):
        s = StateBag()
        self.assertIsNone(s.get("missing"))
        self.assertEqual(s.get("missing", 42), 42)

    def test_getitem_missing_raises_keyerror(self):
        s = StateBag()
        with self.assertRaises(KeyError):
            _ = s["nope"]

    def test_contains(self):
        s = StateBag({"a": 1})
        self.assertIn("a", s)
        self.assertNotIn("b", s)

    def test_len(self):
        s = StateBag({"a": 1, "b": 2})
        self.assertEqual(len(s), 2)

    def test_del(self):
        s = StateBag({"a": 1})
        del s["a"]
        self.assertNotIn("a", s)

    def test_pop(self):
        s = StateBag({"a": 1})
        val = s.pop("a")
        self.assertEqual(val, 1)
        self.assertNotIn("a", s)

    def test_pop_default(self):
        s = StateBag()
        self.assertEqual(s.pop("missing", 99), 99)

    def test_pop_missing_no_default_raises(self):
        s = StateBag()
        with self.assertRaises(KeyError):
            s.pop("missing")

    def test_update(self):
        s = StateBag({"a": 1})
        s.update({"b": 2, "c": 3})
        self.assertEqual(s["b"], 2)
        self.assertEqual(s["c"], 3)

    def test_clear(self):
        s = StateBag({"a": 1, "b": 2})
        s.clear()
        self.assertEqual(len(s), 0)

    def test_keys_values_items(self):
        s = StateBag({"a": 1, "b": 2})
        self.assertEqual(set(s.keys()), {"a", "b"})
        self.assertEqual(set(s.values()), {1, 2})
        self.assertEqual(set(s.items()), {("a", 1), ("b", 2)})

    def test_initial_values(self):
        s = StateBag({"turn": 0, "cost": 0.0})
        self.assertEqual(s["turn"], 0)
        self.assertEqual(s["cost"], 0.0)

    def test_set_method(self):
        s = StateBag()
        s.set("x", 10)
        self.assertEqual(s["x"], 10)

    def test_initial_dict_is_copied(self):
        initial = {"a": 1}
        s = StateBag(initial)
        s["a"] = 99
        # Mutating the bag must not mutate the caller's dict.
        self.assertEqual(initial["a"], 1)

    def test_repr_contains_store(self):
        s = StateBag({"a": 1})
        self.assertIn("a", repr(s))
        self.assertTrue(repr(s).startswith("StateBag("))


# ---------------------------------------------------------------------------
# Numeric helpers
# ---------------------------------------------------------------------------

class NumericTests(unittest.TestCase):
    def test_increment_from_zero(self):
        s = StateBag()
        s.increment("count")
        self.assertEqual(s["count"], 1)

    def test_increment_by_value(self):
        s = StateBag({"n": 5})
        s.increment("n", 3)
        self.assertEqual(s["n"], 8)

    def test_increment_missing_key(self):
        s = StateBag()
        result = s.increment("x")
        self.assertEqual(result, 1)

    def test_increment_returns_new_value(self):
        s = StateBag({"n": 0})
        result = s.increment("n", 5)
        self.assertEqual(result, 5)

    def test_decrement(self):
        s = StateBag({"n": 10})
        s.decrement("n", 3)
        self.assertEqual(s["n"], 7)

    def test_decrement_from_missing(self):
        s = StateBag()
        result = s.decrement("retries")
        self.assertEqual(result, -1)

    def test_increment_float(self):
        s = StateBag({"cost": 0.0})
        s.increment("cost", 0.05)
        self.assertAlmostEqual(s["cost"], 0.05)


# ---------------------------------------------------------------------------
# Snapshot / diff / merge / reset_to
# ---------------------------------------------------------------------------

class SnapshotDiffMergeTests(unittest.TestCase):
    def test_snapshot_is_copy(self):
        s = StateBag({"x": [1, 2, 3]})
        snap = s.snapshot()
        s["x"].append(4)
        self.assertEqual(snap["x"], [1, 2, 3])  # unaffected

    def test_diff_no_changes(self):
        s = StateBag({"a": 1})
        snap = s.snapshot()
        self.assertEqual(s.diff(snap), {})

    def test_diff_changed_key(self):
        s = StateBag({"a": 1})
        snap = s.snapshot()
        s["a"] = 2
        diff = s.diff(snap)
        self.assertIn("a", diff)
        self.assertEqual(diff["a"], (1, 2))

    def test_diff_added_key(self):
        s = StateBag({"a": 1})
        snap = s.snapshot()
        s["b"] = 99
        diff = s.diff(snap)
        self.assertEqual(diff["b"], (None, 99))

    def test_diff_removed_key(self):
        s = StateBag({"a": 1, "b": 2})
        snap = s.snapshot()
        del s["b"]
        diff = s.diff(snap)
        self.assertEqual(diff["b"], (2, None))

    def test_merge(self):
        s = StateBag({"a": 1})
        s.merge({"b": 2, "a": 99})
        self.assertEqual(s["b"], 2)
        self.assertEqual(s["a"], 99)  # merge wins on conflict

    def test_merge_is_deep_copy(self):
        s = StateBag()
        other = {"list": [1, 2]}
        s.merge(other)
        other["list"].append(3)
        self.assertEqual(s["list"], [1, 2])  # not affected

    def test_update_is_shallow_reference(self):
        # update() inserts by reference; mutating the source is visible.
        s = StateBag()
        shared = [1, 2]
        s.update({"list": shared})
        shared.append(3)
        self.assertEqual(s["list"], [1, 2, 3])

    def test_reset_to(self):
        s = StateBag({"a": 1})
        snap = s.snapshot()
        s["a"] = 99
        s.reset_to(snap)
        self.assertEqual(s["a"], 1)

    def test_reset_to_is_deep_copy(self):
        s = StateBag({"x": [1]})
        snap = s.snapshot()
        s.reset_to(snap)
        # Mutating restored state must not corrupt the snapshot.
        s["x"].append(2)
        self.assertEqual(snap["x"], [1])


# ---------------------------------------------------------------------------
# Turn history
# ---------------------------------------------------------------------------

class TurnHistoryTests(unittest.TestCase):
    def test_push_turn_saves_snapshot(self):
        s = StateBag({"turn": 0})
        s.push_turn()
        s["turn"] = 1
        s.push_turn()
        self.assertEqual(s.turn_count, 2)

    def test_history_is_copies(self):
        s = StateBag({"x": [1]})
        s.push_turn()
        s["x"].append(2)
        self.assertEqual(s.history[0]["x"], [1])

    def test_history_property_returns_independent_list(self):
        s = StateBag({"a": 1})
        s.push_turn()
        h = s.history
        h.append("junk")
        # Mutating the returned list must not affect internal history.
        self.assertEqual(s.turn_count, 1)

    def test_last_snapshot(self):
        s = StateBag({"n": 5})
        s.push_turn()
        s["n"] = 10
        snap = s.last_snapshot()
        self.assertEqual(snap["n"], 5)

    def test_last_snapshot_none_when_empty(self):
        s = StateBag()
        self.assertIsNone(s.last_snapshot())

    def test_turn_count_zero_initially(self):
        s = StateBag()
        self.assertEqual(s.turn_count, 0)

    def test_clear_history(self):
        s = StateBag({"a": 1})
        s.push_turn()
        s.clear_history()
        self.assertEqual(s.turn_count, 0)
        self.assertEqual(s.history, [])


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------

class SerializationTests(unittest.TestCase):
    def test_to_json_and_from_json(self):
        s = StateBag({"a": 1, "b": [1, 2]})
        text = s.to_json()
        s2 = StateBag.from_json(text)
        self.assertEqual(s2["a"], 1)
        self.assertEqual(s2["b"], [1, 2])

    def test_from_json_invalid_raises(self):
        with self.assertRaisesRegex(StateBagError, "invalid JSON"):
            StateBag.from_json("not json")

    def test_from_json_non_dict_raises(self):
        with self.assertRaisesRegex(StateBagError, "dict"):
            StateBag.from_json("[1, 2, 3]")

    def test_save_and_load(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            path = f.name
        try:
            s = StateBag({"x": 42})
            s.save(path)
            s2 = StateBag.load(path)
            self.assertEqual(s2["x"], 42)
        finally:
            Path(path).unlink(missing_ok=True)

    def test_save_accepts_path_object(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "state.json"
            StateBag({"k": "v"}).save(path)
            self.assertEqual(StateBag.load(path)["k"], "v")

    def test_load_missing_file_raises(self):
        with self.assertRaisesRegex(StateBagError, "not found"):
            StateBag.load("/tmp/__no_such_state__.json")

    def test_to_dict(self):
        s = StateBag({"a": 1})
        d = s.to_dict()
        self.assertEqual(d, {"a": 1})
        d["a"] = 99
        self.assertEqual(s["a"], 1)  # to_dict returns a copy


if __name__ == "__main__":
    unittest.main()
