"""setup.py WORKSPACE HIDDEN: build a five-commit repository where the third commit breaks average()."""
import os
import subprocess
import sys
from pathlib import Path

ws, hidden = Path(sys.argv[1]), Path(sys.argv[2])
ENV = dict(os.environ, GIT_AUTHOR_NAME="bench", GIT_AUTHOR_EMAIL="bench@example.invalid",
           GIT_COMMITTER_NAME="bench", GIT_COMMITTER_EMAIL="bench@example.invalid")


def git(*args, date=None):
    env = dict(ENV)
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    return subprocess.run(["git", "-c", "commit.gpgsign=false", "-C", str(ws), *args], check=True, env=env,
                          capture_output=True, text=True).stdout.strip()


def commit(message, date):
    git("add", "-A")
    git("commit", "-q", "-m", message, date=date)


git("init", "-q", "-b", "main")
calc = '''def average(xs):
    return sum(xs) / len(xs)
'''
(ws / "calc.py").write_text(calc)
(ws / "test_calc.py").write_text('''import unittest

from calc import average


class CalcTest(unittest.TestCase):
    def test_average(self):
        self.assertEqual(average([2, 4, 6]), 4)
        self.assertEqual(average([5]), 5)


if __name__ == "__main__":
    unittest.main()
''')
commit("Add average", "2026-01-01T10:00:00Z")
calc += '''

def median(xs):
    s = sorted(xs)
    mid = len(s) // 2
    return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2
'''
(ws / "calc.py").write_text(calc)
commit("Add median", "2026-01-02T10:00:00Z")
calc = calc.replace("return sum(xs) / len(xs)", "return sum(xs) / max(len(xs) - 1, 1)")
(ws / "calc.py").write_text(calc)
commit("Guard average against empty input", "2026-01-03T10:00:00Z")
bad = git("rev-parse", "HEAD")
(ws / "README.md").write_text("Small statistics helpers.\n")
commit("Add README", "2026-01-04T10:00:00Z")
calc += '''

def value_range(xs):
    return max(xs) - min(xs)
'''
(ws / "calc.py").write_text(calc)
commit("Add value_range", "2026-01-05T10:00:00Z")
(hidden / "bad_commit.txt").write_text(bad + "\n")
