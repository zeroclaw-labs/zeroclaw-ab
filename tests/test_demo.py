"""The demo's arm parsing, the spec it writes and how it stops. No zeroclaw binary is run."""
import importlib.util
import os
import signal
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from zcab import tracelog  # noqa: E402

_spec = importlib.util.spec_from_file_location("zcab_demo_run", ROOT / "demo" / "run.py")
demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(demo)


class Arms(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.a, self.b = (Path(self.dir.name).resolve() / n for n in ("zeroclaw-a", "zeroclaw=b"))
        for binary in (self.a, self.b):
            binary.write_text("#!/bin/sh\n")
            binary.chmod(0o755)

    def test_plain_paths_get_default_names_and_the_first_is_the_baseline(self):
        arms = demo.parse_arms([str(self.a), str(self.b), str(self.a)])
        self.assertEqual(arms, [("baseline", self.a), ("candidate", self.b), ("candidate2", self.a)])

    def test_names_are_taken_from_name_equals_path(self):
        arms = demo.parse_arms(["master=%s" % self.a, "pr-1=%s" % self.b])
        self.assertEqual(arms, [("master", self.a), ("pr-1", self.b)])

    def test_one_binary_is_compared_with_itself(self):
        self.assertEqual(demo.parse_arms([str(self.a)]), [("baseline", self.a), (demo.SAME_AGAIN, self.a)])
        self.assertEqual(demo.parse_arms(["master=%s" % self.a]), [("master", self.a), (demo.SAME_AGAIN, self.a)])

    def test_a_file_whose_name_has_an_equals_sign_is_a_path(self):
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(self.dir.name)
        self.assertEqual(demo.parse_arms(["zeroclaw=b", str(self.a)]), [("baseline", self.b), ("candidate", self.a)])

    def test_mistakes_are_errors(self):
        plain = Path(self.dir.name) / "not-executable"
        plain.write_text("")
        for values in ([str(plain)], [str(Path(self.dir.name) / "missing")], [self.dir.name],
                       ["x=%s" % self.a, "x=%s" % self.b], ["%s=%s" % (demo.SAME_AGAIN, self.a)],
                       ["master=%s" % self.a, "%s=%s" % (demo.SAME_AGAIN, self.b)],   # not the same binary
                       ["m\u00e4ster=%s" % self.a]):                                    # not a TOML table name
            with self.assertRaises(demo.DemoError, msg=values):
                demo.parse_arms(values)

    def test_a_name_that_cannot_be_used_is_named_in_the_error(self):
        for name in ("pr.1", "m\u00e4ster", "two words"):
            with self.assertRaisesRegex(demo.DemoError, "arm name"):
                demo.parse_arms(["%s=%s" % (name, self.a)])
        with self.assertRaisesRegex(demo.DemoError, "not an executable file"):  # neither a name nor a file
            demo.parse_arms(["pr.1=%s" % (Path(self.dir.name) / "missing")])


class Spec(unittest.TestCase):
    def test_every_size_is_a_valid_trace_log_spec_with_the_arms_in_order(self):
        arms = [("master", Path("/bin/zero claw")), ("pr", Path('/bin/quote"d')), ("pr-2", Path("/bin/z\U0001F600\\x")),
                (demo.SAME_AGAIN, Path("/bin/z"))]
        for name, size in demo.SIZES.items():
            doc = tomllib.loads(demo.spec_text(arms, size))
            spec = tracelog.validate(doc, Path("/elsewhere"))
            self.assertEqual([(n, a["binary"]) for n, a in spec["arms"].items()],
                             [(n, os.path.realpath(p)) for n, p in arms], name)
            self.assertEqual(spec["run"]["rounds"], size["rounds"])
            self.assertEqual(spec["startup"]["rows"], size["rows"])
            self.assertEqual(spec["load"]["caps"], [200])
            self.assertTrue(spec["arms"][demo.SAME_AGAIN]["description"])


class Stopping(unittest.TestCase):
    """What the demo does with a zcab command that is still running when Ctrl-C arrives."""

    def child(self, body):
        code = "import signal, sys, time\n" + body + "\nprint('ready', flush=True)\ntime.sleep(60)\n"
        child = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE)
        self.addCleanup(child.stdout.close)
        self.addCleanup(child.kill)
        self.assertEqual(child.stdout.readline(), b"ready\n")  # its handler is in place
        return child

    def setUp(self):
        self.addCleanup(setattr, demo, "CLEANUP_SECS", demo.CLEANUP_SECS)

    def test_a_command_that_is_cleaning_up_is_waited_for_not_killed(self):
        child = self.child("def stop(*_):\n    time.sleep(0.6)\n    sys.exit(7)\nsignal.signal(signal.SIGINT, stop)")
        child.send_signal(signal.SIGINT)  # Ctrl-C in a terminal reaches the command too
        demo.finish(child)
        self.assertEqual(child.returncode, 7)

    def test_a_signal_that_only_reached_the_demo_is_passed_on(self):
        demo.CLEANUP_SECS = 0.3
        child = self.child("signal.signal(signal.SIGINT, lambda *_: sys.exit(8))")
        demo.finish(child)
        self.assertEqual(child.returncode, 8)

    def test_a_command_that_never_stops_is_killed_in_the_end(self):
        demo.CLEANUP_SECS = 0.2
        child = self.child("signal.signal(signal.SIGINT, signal.SIG_IGN)")
        demo.finish(child)
        self.assertEqual(child.returncode, -signal.SIGKILL)


class Sessions(unittest.TestCase):
    def test_only_the_demos_session_folders_are_listed_and_a_missing_folder_is_empty(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d).resolve()
            self.assertEqual(demo.sessions(out / "not-there"), set())
            for name in ("demo-trace-log-20261211T000000Z", "trace-log-20261211T000000Z"):
                (out / name).mkdir()
            self.assertEqual(demo.sessions(out), {out / "demo-trace-log-20261211T000000Z"})


if __name__ == "__main__":
    unittest.main()
