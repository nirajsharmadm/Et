"""Dependency-free subprocess regressions; also picked up by pytest."""
import sys
import unittest

from et.process import WorkerFailure, WorkerTimeout, invoke_worker


class WorkerTests(unittest.TestCase):
    def test_success_and_stdin_transport(self):
        result = invoke_worker("https://example.com/?private=value", command=[
            sys.executable, "-c", "import json,sys; print(json.dumps(json.load(sys.stdin)))"
        ])
        self.assertEqual(result["url"], "https://example.com/?private=value")

    def test_enforces_deadline(self):
        with self.assertRaises(WorkerTimeout):
            invoke_worker("https://example.com/", timeout=0.2, command=[
                sys.executable, "-c", "import time; time.sleep(60)"
            ])

    def test_handles_nonzero_exit(self):
        with self.assertRaises(WorkerFailure):
            invoke_worker("https://example.com/", command=[
                sys.executable, "-c", "import sys; sys.exit(1)"
            ])

    def test_invalid_json(self):
        for payload in ["not json", "[]", "null"]:
            with self.subTest(payload=payload), self.assertRaises(WorkerFailure):
                invoke_worker("https://example.com/", command=[
                    sys.executable, "-c", f"print({payload!r})"
                ])
