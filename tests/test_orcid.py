import contextlib
import io
import os
import subprocess
import sys
import unittest
from unittest import mock

from orcid_check import cli
from tree_check import classify_entries, scan_tree

CLEAN = b"https://orcid.org/0000-0000-0000-0001"
USERINFO = b"user" + b"@" + b"orcid.org"
PATH = "0000-0000-0000-0001"
HELP = "orcid-check: check one saved ORCID https URI\nusage: orcid-check <file>\n"
USAGE = "usage: orcid-check <file>\n"
PATHS = ["0000-0000-0000-0060", "0000-0000-0000-0001", "0000-0000-0000-0052", "0000-0000-0000-0183", "0000-0000-0000-0044", "0000-0000-0000-0095", "0000-0000-0000-0036", "0000-0000-0000-0087", "0000-0000-0000-0028", "0000-0000-0000-0079", "0000-0000-0000-001X"]


class CliTests(unittest.TestCase):
    def run_main(self, args, reader=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = cli.main(args, reader)
        return status, out.getvalue(), err.getvalue()

    def content(self, data, expected, status=1):
        self.assertEqual(self.run_main(["input"], lambda path: data), (status, expected + "\n", ""))

    def test_arguments(self):
        reader = mock.Mock(side_effect=AssertionError("reader called"))
        for arg in ("-h", "--help"):
            with self.subTest(arg=arg):
                self.assertEqual(self.run_main([arg], reader), (0, HELP, ""))
        for args in ([], ["a", "b"], ["-h", "a"], ["--unknown"], ["-"], ["-bad\nline"]):
            with self.subTest(args=args):
                self.assertEqual(self.run_main(args, reader), (2, "", USAGE))
        reader.assert_not_called()

    def test_help_columns(self):
        for columns in ("20", "80"):
            result = subprocess.run([sys.executable, "-B", "-m", "orcid_check", "--help"], capture_output=True, env={"COLUMNS": columns})
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, HELP.encode(), b""))

    def test_reader_errors(self):
        def fail(path):
            raise OSError()
        for reader in (fail, lambda path: "unreadable", lambda path: "too-large"):
            result = "too-large" if reader is not fail and reader("x") == "too-large" else "unreadable"
            self.assertEqual(self.run_main(["input"], reader), (1, "error " + result + "\n", ""))
        self.assertEqual(self.run_main([os.path.dirname(__file__)]), (1, "error unreadable\n", ""))
        self.assertEqual(self.run_main(["missing-file"]), (1, "error unreadable\n", ""))

    def test_real_reader_modes_and_cap(self):
        with mock.patch.object(cli.os, "lstat") as lstat, mock.patch.object(cli.os, "open") as opened:
            lstat.return_value.st_mode = 0o120777
            self.assertEqual(self.run_main(["input"]), (1, "error unreadable\n", ""))
            opened.assert_not_called()
        with mock.patch.object(cli.os, "lstat") as lstat, mock.patch.object(cli.os, "open", return_value=5), mock.patch.object(cli.os, "read", side_effect=IsADirectoryError(21, "directory")), mock.patch.object(cli.os, "close"):
            lstat.return_value.st_mode = 0o100644
            self.assertEqual(self.run_main(["input"]), (1, "error unreadable\n", ""))
        for data, expected in ((b"A" * 257, "too-large"), (b"A" * 256, "bad-uri"), (CLEAN + b"A" * 257, "too-large")):
            with self.subTest(expected=expected), mock.patch.object(cli.os, "lstat") as lstat, mock.patch.object(cli.os, "open", return_value=5), mock.patch.object(cli.os, "read", side_effect=[data[:257], b""]), mock.patch.object(cli.os, "close"):
                lstat.return_value.st_mode = 0o100644
                self.assertEqual(self.run_main(["input"]), (1, "error " + expected + "\n", ""))

    def test_samples_and_modules(self):
        for module in ("orcid_check", "orcid_check.cli"):
            result = subprocess.run([sys.executable, "-B", "-m", module, "samples/clean.txt"], capture_output=True)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, ("orcid " + PATH + "\n").encode(), b""))
        self.assertEqual(self.run_main(["samples/clean.txt"]), (0, "orcid " + PATH + "\n", ""))
        self.assertEqual(self.run_main(["samples/failing.txt"]), (1, "error bad-check\n", ""))
        for name, data in (("clean", CLEAN), ("failing", CLEAN[:-1] + b"0")):
            with open("samples/" + name + ".txt", "rb") as sample:
                self.assertEqual(sample.read(), data + b"\n")

    def test_content_rules(self):
        cases = [
            (CLEAN, "orcid " + PATH, 0), (CLEAN + b"\n", "orcid " + PATH, 0),
            (CLEAN[:-1] + b"X\n", "error bad-check", 1),
            (CLEAN + b"\r\n", "error bad-line", 1), (b"\r", "error bad-line", 1), (CLEAN + b"\n" + CLEAN + b"\n", "error bad-line", 1),
            (b"", "error bad-uri", 1), (b"\n", "error bad-uri", 1), (CLEAN + b" ", "error bad-uri", 1), (CLEAN + b"%", "error bad-uri", 1), (b"https://orcid.org/\xd9\xa1", "error bad-uri", 1), (CLEAN + b"\0", "error bad-uri", 1), (b"ZZZZQQQQ", "error bad-uri", 1), (PATH.encode(), "error bad-uri", 1),
            (CLEAN.replace(b"https", b"ftp"), "error bad-uri", 1), (CLEAN.replace(b"https", b"HTTPS"), "error bad-uri", 1), (CLEAN.replace(b"orcid.org", b"ORCID.org"), "error bad-uri", 1), (CLEAN.replace(b"orcid.org", b"www.orcid.org"), "error bad-uri", 1), (CLEAN.replace(b"orcid.org", b"orcid.org."), "error bad-uri", 1),
            (CLEAN.replace(b"orcid.org", USERINFO), "error bad-uri", 1), (CLEAN.replace(b"https://orcid.org", b"http://" + USERINFO), "error bad-uri", 1), (CLEAN.replace(b"orcid.org", b"orcid.org:443"), "error bad-uri", 1), (CLEAN.replace(b"https://orcid.org", b"http://orcid.org:443"), "error bad-uri", 1),
            (b"http://orcid.org", "error bad-scheme", 1), (b"http://orcid.org/", "error bad-scheme", 1), (b"http://orcid.org/0000-0000-0000-0000", "error bad-scheme", 1), (b"http://orcid.org/?x", "error bad-scheme", 1),
            (b"https://orcid.org", "error bad-uri", 1), (CLEAN + b"?x", "error bad-uri", 1), (CLEAN + b"#x", "error bad-uri", 1), (CLEAN + b"/", "error bad-uri", 1), (CLEAN.replace(b"org/", b"org//"), "error bad-uri", 1), (b"https://orcid.org/foo://bar", "error bad-uri", 1),
            (b"https://orcid.org/", "error bad-path", 1), (CLEAN.replace(b"-", b""), "error bad-path", 1), (CLEAN[:-1], "error bad-path", 1), (CLEAN + b"1", "error bad-path", 1), (CLEAN.replace(b"-", b"--", 1), "error bad-path", 1), (CLEAN + b"-", "error bad-path", 1), (CLEAN + b"-0000", "error bad-path", 1),
            (CLEAN.replace(b"0000-", b"000A-", 1), "error bad-digit", 1), (CLEAN.replace(b"0000-", b"000X-", 1), "error bad-digit", 1), (CLEAN.replace(b"0000-", b"000.-", 1), "error bad-digit", 1), (b"https://orcid.org/0000-0000-0000-001x", "error bad-digit", 1),
        ]
        for data, expected, status in cases:
            with self.subTest(data=data):
                self.content(data, expected, status)

    def test_all_check_characters(self):
        for path in PATHS:
            with self.subTest(path=path):
                self.content(b"https://orcid.org/" + path.encode() + b"\n", "orcid " + path, 0)
                wrong = path[:-1] + ("1" if path[-1] == "0" else "0")
                self.content(b"https://orcid.org/" + wrong.encode(), "error bad-check")


class ProjectTests(unittest.TestCase):
    def test_metadata_and_readme(self):
        with open("pyproject.toml", encoding="utf-8") as source:
            metadata = source.read()
        for item in ('name = "orcid-check"', 'version = "0.1.0"', 'requires-python = ">=3.9"', 'license = "MIT"', 'dependencies = []', 'description = "Check one saved ORCID https URI against the published checksum loop."', 'keywords = ["orcid", "checksum", "mod-11-2", "identifier", "uri", "check-digit"]', 'orcid-check = "orcid_check.cli:main"', 'packages = ["orcid_check"]', 'https://github.com/bde-labs/orcid-check/issues'):
            self.assertIn(item, metadata)
        with open("README.md", encoding="utf-8") as source:
            readme = source.read()
        self.assertTrue(readme.startswith("Check one saved ORCID https URI against the published checksum loop."))
        for item in ("https://github.com/bde-labs/orcid-check/actions/workflows/checks.yml/badge.svg", "Python 3.9+", "uvx --from git+https://github.com/bde-labs/orcid-check orcid-check samples/clean.txt", "pipx install git+https://github.com/bde-labs/orcid-check", "python3 -B -m orcid_check", "orcid " + PATH, "What it checks", "Scope and non-goals", "Contributing"):
            self.assertIn(item, readme)

    def test_package_imports_and_check_script(self):
        for name in ("__init__.py", "__main__.py", "cli.py"):
            with open("orcid_check/" + name, encoding="utf-8") as source:
                text = source.read()
            for forbidden in ("argparse", "urllib", "ipaddress", "socket", "pathlib"):
                self.assertNotIn(forbidden, text)
        with open("check", encoding="utf-8") as source:
            script = source.read()
        self.assertIn("python3 -B", script)
        self.assertIn("unittest discover", script)
        self.assertNotIn("mktemp", script)


class TreeTests(unittest.TestCase):
    def test_classifier(self):
        cases = [([('.git', 'directory', b''), ('.git/object', 'file', b'\0')], None), ([('.git', 'file', b'\0')], None), ([('.git', 'symlink', b'')], 'symlink: .git'), ([('samples/clean.txt', 'symlink', b'')], 'symlink: samples/clean.txt'), ([('a/file', 'file', b'\0')], 'nul: a/file'), ([('a/file', 'file', b'\xff')], 'utf8: a/file'), ([('a/__pycache__', 'directory', b'')], 'pycache: a/__pycache__')]
        for entries, expected in cases:
            with self.subTest(entries=entries):
                self.assertEqual(classify_entries(entries), expected)

    def test_real_tree(self):
        self.assertIsNone(scan_tree('.'))


if __name__ == '__main__':
    unittest.main()
