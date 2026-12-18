"""The trace-log benchmark's spec checks, file accounting and report. No binary needed."""
import json
import sys
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from zcab import tracelog  # noqa: E402

SPEC = {"run": {"name": "t"}, "arms": {"a": {"binary": "zeroclaw-a"}, "b": {"binary": "zeroclaw-b", "description": "the change"}}}


def snapshot(ids, tail=b""):
    return b"".join(json.dumps({"id": i}).encode() + b"\n" for i in ids) + tail


class Spec(unittest.TestCase):
    def test_defaults_fill_in_and_binaries_resolve_from_the_spec_folder(self):
        spec = tracelog.validate({k: dict(v) for k, v in SPEC.items()}, Path("/specs"))
        self.assertEqual(spec["run"]["rounds"], 3)
        self.assertEqual(spec["startup"]["rows"], [0, 200, 20000])
        self.assertEqual(spec["load"]["caps"], [200, 2000])
        self.assertEqual(list(spec["arms"]), ["a", "b"])
        self.assertEqual(spec["arms"]["a"]["binary"], "/specs/zeroclaw-a")
        self.assertEqual(spec["arms"]["b"]["description"], "the change")

    def test_mistakes_are_errors(self):
        bad = [
            {"run": {}, "arms": SPEC["arms"]},                                      # no name
            {"run": {"name": "has space"}, "arms": SPEC["arms"]},
            {"run": {"name": "t", "round": 2}, "arms": SPEC["arms"]},               # unknown key
            {"run": {"name": "t"}, "arms": {}},                                     # no arm
            {"run": {"name": "t"}, "arms": {"a": {"description": "no binary"}}},
            {"run": {"name": "t"}, "arms": {"a": {"binary": "z", "risk_profile": {}}}},
            {"run": {"name": "t"}, "model": {}, "arms": SPEC["arms"]},              # not an agent spec
            {"run": {"name": "t"}, "load": {"caps": [0]}, "arms": SPEC["arms"]},
            {"run": {"name": "t"}, "load": {"rate": -1}, "arms": SPEC["arms"]},
            {"run": {"name": "t"}, "load": {"stop_after": -1}, "arms": SPEC["arms"]},
            {"run": {"name": "t"}, "startup": {"rows": [-1]}, "arms": SPEC["arms"]},
            {"run": {"name": "t"}, "startup": {"command": "providers"}, "arms": SPEC["arms"]},
            {"run": {"name": "t", "rounds": True}, "arms": SPEC["arms"]},
        ]
        for doc in bad:
            with self.assertRaises(tracelog.TraceLogError, msg=doc):
                tracelog.validate(doc, Path("/"))


class Pieces(unittest.TestCase):
    def test_a_synthetic_row_is_current_format(self):
        row = tracelog.synthetic_row(7)
        line = json.dumps(row, separators=(",", ":"))
        self.assertEqual(json.loads(line)["id"], "00000000-0000-4000-8000-000000000007")
        # The start-up check migrates rows that carry `event_type`; these must give it nothing to do.
        self.assertNotIn("event_type", line)
        self.assertIn("@timestamp", row)
        self.assertTrue(600 < len(line) < 800, len(line))

    def test_config_is_valid_toml(self):
        doc = tomllib.loads(tracelog.render_config(4, cap=2000))
        self.assertEqual(doc, {"schema_version": 4, "observability": {"log_persistence": "rolling", "log_persistence_max_entries": 2000}})
        self.assertNotIn("log_persistence_max_entries", tomllib.loads(tracelog.render_config(3))["observability"])

    def test_a_row_still_being_written_is_not_counted(self):
        ids, bad, _ = tracelog.parse_ids(snapshot(["a", "b"], tail=b'{"id":"c"'))
        self.assertEqual((ids, bad), (["a", "b"], 0))

    def test_lines_that_are_not_rows_are_counted(self):
        ids, bad, _ = tracelog.parse_ids(b'{"id":"a"}\n\nnot json\n{"no_id":1}\n{"id":"b"}\n')
        self.assertEqual((ids, bad), (["a", "b"], 2))

    def test_rows_that_report_lost_events_are_read(self):
        notice = b'{"id":"n","message":"12 log event(s) were not written","attributes":{"events_lost":12,"writer_stalled":12}}\n'
        mention = b'{"id":"m","message":"the word events_lost in a message is not a report"}\n'
        ids, bad, lost = tracelog.parse_ids(b'{"id":"a"}\n' + notice + mention)
        self.assertEqual((ids, bad, lost), (["a", "n", "m"], 0, {"n": 12}))

    def test_warnings_are_counted_by_line(self):
        text = "x log: writer queue full; dropping event\ny\nz log: writer queue full; dropping event\nlog: worker write failed\n"
        self.assertEqual(tracelog.count_warnings(text), {"events_dropped": 2, "writes_failed": 1})


class Watching(unittest.TestCase):
    def test_a_trim_from_the_front_is_not_a_loss(self):
        w = tracelog.Watch(cap=4)
        w.observe(1, ["a", "b", "c"], 0)
        w.observe(1, ["a", "b", "c", "d", "e"], 0)
        w.observe(2, ["b", "c", "d", "e"], 0)          # replaced: the oldest row is gone
        w.observe(2, ["b", "c", "d", "e", "f"], 0)
        r = w.result()
        self.assertEqual(r["rows_written"], 6)
        self.assertEqual(r["file_replacements_seen"], 1)
        self.assertEqual((r["max_rows"], r["min_rows_once_full"]), (5, 4))
        self.assertEqual((r["snapshots_missing_rows"], r["snapshots_out_of_order"]), (0, 0))

    def test_replacements_are_counted_when_inode_numbers_come_back(self):
        # ext4 gives a freed inode number to the next file, so a writer that renames a
        # temporary file over the log moves between two numbers.
        w = tracelog.Watch(cap=3)
        w.observe(7, ["a", "b", "c"], 0)
        w.observe(8, ["b", "c", "d"], 0)
        w.observe(7, ["c", "d", "e"], 0)
        w.observe(8, ["d", "e", "f"], 0)
        self.assertEqual(w.result()["file_replacements_seen"], 3)

    def test_a_trim_shows_even_when_the_inode_number_is_the_same(self):
        # Two replacements between snapshots put the same number back; the first row moved.
        w = tracelog.Watch(cap=3)
        w.observe(7, ["a", "b", "c"], 0)
        w.observe(7, ["c", "d", "e"], 0)
        self.assertEqual(w.result()["file_replacements_seen"], 1)

    def test_appends_and_an_empty_file_are_not_replacements(self):
        w = tracelog.Watch(cap=9)
        w.observe(7, [], 0)
        w.observe(7, ["a"], 0)
        w.observe(7, ["a", "b"], 0)
        w.observe(7, ["a", "b"], 0)
        self.assertEqual(w.result()["file_replacements_seen"], 0)

    def test_a_new_inode_number_counts_when_the_first_row_is_the_same(self):
        w = tracelog.Watch(cap=9)
        w.observe(7, ["a", "b"], 0)
        w.observe(8, ["a", "b", "c"], 0)                # rewritten without a trim
        self.assertEqual(w.result()["file_replacements_seen"], 1)

    def test_a_replacement_seen_through_an_empty_reading_counts_once(self):
        w = tracelog.Watch(cap=9)
        w.observe(7, ["a", "b"], 0)
        w.observe(7, [], 0)                             # emptied in place,
        w.observe(7, ["c"], 0)                          # then written again
        self.assertEqual(w.result()["file_replacements_seen"], 1)
        w = tracelog.Watch(cap=9)
        w.observe(7, ["a", "b"], 0)
        w.observe(8, [], 0)                             # a new, still empty file,
        w.observe(8, ["c"], 0)                          # then its first row
        self.assertEqual(w.result()["file_replacements_seen"], 1)

    def test_two_replacements_either_side_of_an_empty_reading_count_twice(self):
        w = tracelog.Watch(cap=9)
        w.observe(7, ["a"], 0)
        w.observe(8, [], 0)                             # a new, still empty file,
        w.observe(7, ["b"], 0)                          # then another, on the first one's number
        self.assertEqual(w.result()["file_replacements_seen"], 2)

    def test_a_row_gone_from_the_middle_is_a_loss(self):
        w = tracelog.Watch(cap=10)
        w.observe(1, ["a", "b", "c", "d"], 0)
        w.observe(2, ["a", "d", "e"], 0)               # b and c vanished between a and d
        r = w.result()
        self.assertEqual((r["snapshots_missing_rows"], r["most_rows_missing"]), (1, 2))

    def test_rows_that_change_places_are_reported(self):
        w = tracelog.Watch(cap=10)
        w.observe(1, ["a", "b", "c"], 0)
        w.observe(1, ["a", "c", "b"], 0)
        self.assertEqual(w.result()["snapshots_out_of_order"], 1)

    def test_a_lost_event_report_is_counted_once_however_often_it_is_seen(self):
        w = tracelog.Watch(cap=3)
        w.observe(1, ["a", "n"], 0, {"n": 12})
        w.observe(1, ["a", "n", "b"], 0, {"n": 12})
        w.observe(2, ["n", "b", "o"], 0, {"n": 12, "o": 3})
        self.assertEqual(w.result()["events_lost_reported"], 15)

    def test_the_fill_phase_does_not_set_the_low_mark(self):
        w = tracelog.Watch(cap=3)
        w.observe(1, ["a"], 0)
        self.assertIsNone(w.result()["min_rows_once_full"])
        w.observe(1, ["a", "b", "c"], 0)
        w.observe(2, ["b", "c"], 0)
        self.assertEqual(w.result()["min_rows_once_full"], 2)


class Order(unittest.TestCase):
    def test_every_arm_goes_first_once_in_every_measurement(self):
        # Also when the number of measurements in a round is a multiple of the number of arms,
        # which used to give each measurement the same order in every round.
        for arms in (["a", "b"], ["a", "b", "c"], ["a", "b", "c", "d"]):
            for measurements in range(1, 8):
                for index in range(measurements):
                    orders = [tracelog.arm_order(arms, rnd, index) for rnd in range(1, len(arms) + 1)]
                    self.assertEqual(sorted(o[0] for o in orders), arms, (arms, measurements, index))
                    for o in orders:
                        self.assertEqual(sorted(o), arms)

    def test_measurements_in_one_round_start_with_different_arms(self):
        firsts = [tracelog.arm_order(["a", "b", "c"], 1, index)[0] for index in range(3)]
        self.assertEqual(firsts, ["a", "b", "c"])

    def test_rounds_on_the_command_line_must_be_positive(self):
        spec = tracelog.validate({k: dict(v) for k, v in SPEC.items()}, Path("/specs"))
        for rounds in (0, -1):
            with self.assertRaises(tracelog.TraceLogError):
                tracelog.run(spec, "/nonexistent-zcab-out", rounds=rounds)


class Report(unittest.TestCase):
    def test_tables_compare_each_arm_with_the_first(self):
        meta = {"name": "demo", "started": "2026-12-10T00:00:00Z", "rounds": 2, "system": "Linux x86_64",
                "startup": {"rows": [0, 20000], "runs": 20, "command": ["providers"]},
                "load": {"caps": [200], "requests": 3000, "rate": 0, "log_level": "trace", "poll_ms": 10},
                "arms": {"master": {"binary": "zeroclaw-master", "version": "zeroclaw 1", "sha256": "a" * 64, "description": ""},
                         "pr": {"binary": "zeroclaw-pr", "version": "zeroclaw 2", "sha256": "b" * 64, "description": "fix"}}}
        load = {"rows_written": 1000, "file_replacements_seen": 800, "max_rows": 201, "min_rows_once_full": 200, "snapshots": 9,
                "snapshots_missing_rows": 0, "most_rows_missing": 0, "snapshots_out_of_order": 0, "invalid_lines": 0,
                "events_dropped": 500, "writes_failed": 0, "requests_failed": 0, "load_secs": 3.0, "temp_files_left": 1,
                "disk_bytes_written": 80_000_000, "rows_written_after_stop": 21, "events_lost_reported": 0}
        rows = []
        for rnd in (1, 2):
            rows += [{"round": rnd, "kind": "startup", "size": 0, "arm": "master", "median_ms": 20.0, "min_ms": 19.0, "rows_after": 0},
                     {"round": rnd, "kind": "startup", "size": 0, "arm": "pr", "median_ms": 20.0, "min_ms": 19.0, "rows_after": 0},
                     {"round": rnd, "kind": "startup", "size": 20000, "arm": "master", "median_ms": 100.0 + rnd, "min_ms": 90.0, "rows_after": 20000},
                     {"round": rnd, "kind": "startup", "size": 20000, "arm": "pr", "median_ms": 25.0, "min_ms": 24.0, "rows_after": 20000},
                     {"round": rnd, "kind": "load", "size": 200, "arm": "master", **load},
                     {"round": rnd, "kind": "load", "size": 200, "arm": "pr", **{**load, "rows_written": 4000, "events_dropped": 0,
                                                                                "rows_written_after_stop": 600, "events_lost_reported": 7,
                                                                                "file_replacements_seen": 78, "max_rows": 251,
                                                                                "temp_files_left": 0, "disk_bytes_written": None}}]
        text = tracelog.render(meta, rows)
        self.assertIn("| `master` (baseline) | zeroclaw-master | zeroclaw 1 | `aaaaaaaaaaaa` |", text)
        self.assertIn("| Median, rows in the log | `master` | `pr` |", text)
        self.assertIn("| 20,000 | 101.5 ms | 25.0 ms (-76.5 ms) |", text)
        self.assertIn("| Fastest run, rows in the log | `master` | `pr` |", text)
        self.assertIn("| 20,000 | 90.0 ms | 24.0 ms (-66.0 ms) |", text)
        self.assertIn("sent back to back, then SIGTERM after 3 s.", text)
        self.assertIn("| Of those, written after the stop signal | 21 | 600 |", text)
        self.assertIn("| Events the log reports as lost | 0 | 7 |", text)
        self.assertIn("| Seconds to send the requests | 3.0 s | 3.0 s |", text)
        self.assertIn("| Events dropped (`writer queue full`) | 500 | 0 |", text)
        self.assertIn("| Rows that reached the file | 1,000 | 4,000 |", text)
        self.assertIn("| Daemon disk writes | 80 MB | n/a |", text)
        self.assertIn("| Daemon disk writes per row | 80.0 KB | n/a |", text)

    def test_a_session_without_start_up_runs_has_no_start_up_section(self):
        meta = {"name": "demo", "started": "2026-12-10T00:00:00Z", "rounds": 1, "system": "Linux x86_64",
                "startup": {"rows": [], "runs": 20, "command": ["providers"]},
                "load": {"caps": [], "requests": 1, "rate": 0, "log_level": "trace", "poll_ms": 10},
                "arms": {"a": {"binary": "z", "version": "v", "sha256": "c" * 64, "description": ""}}}
        text = tracelog.render(meta, [])
        self.assertNotIn("Start-up", text)
        self.assertIn("| `a` (baseline) | z | v |", text)


if __name__ == "__main__":
    unittest.main()
