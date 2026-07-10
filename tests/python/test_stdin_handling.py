"""Regression tests for the CLI's piped-stdin handling.

The PowerShell shims deliberately give the CLI a closed, empty pipe instead
of an inherited stdin (an inherited handle that never closes would block
`atlas evidence` forever under CI/automation). PowerShell emits a UTF-8 BOM
preamble when such a pipeline closes with no objects, so `_stdin_text` must
treat BOM-only input as "nothing was piped" while preserving real content.
"""

from __future__ import annotations

import io
import sys
import unittest

from atlas_cli import cli


class _FakeStdin(io.StringIO):
    def isatty(self) -> bool:  # StringIO already returns False; be explicit.
        return False


class StdinHandlingTests(unittest.TestCase):
    def _with_stdin(self, text: str):
        original = sys.stdin
        sys.stdin = _FakeStdin(text)
        try:
            return cli._stdin_text()
        finally:
            sys.stdin = original

    def test_bom_only_pipe_means_no_input(self) -> None:
        self.assertIsNone(self._with_stdin("﻿"))

    def test_whitespace_only_pipe_means_no_input(self) -> None:
        self.assertIsNone(self._with_stdin("\n  \r\n"))

    def test_cp1252_mojibake_bom_means_no_input(self) -> None:
        # On Windows the BOM bytes EF BB BF decode as "\xef\xbb\xbf" when
        # stdin uses cp1252/latin-1 instead of utf-8.
        self.assertIsNone(self._with_stdin("\xef\xbb\xbf"))
        self.assertIsNone(self._with_stdin("\xef\xbb\xbf\r\n"))

    def test_empty_pipe_means_no_input(self) -> None:
        self.assertIsNone(self._with_stdin(""))

    def test_real_output_survives_with_bom_stripped(self) -> None:
        text = "﻿============ 3 passed in 0.12s ============\n"
        result = self._with_stdin(text)
        self.assertIsNotNone(result)
        self.assertNotIn("﻿", result)
        self.assertIn("3 passed", result)

    def test_real_output_without_bom_is_unchanged(self) -> None:
        text = "Tests:       24 passed, 24 total\n"
        self.assertEqual(self._with_stdin(text), text)


if __name__ == "__main__":
    unittest.main()
