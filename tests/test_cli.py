"""CLI 冒烟测试：--demo 真控制、--help 与关键输出字段。"""

from __future__ import annotations

import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.cli import main  # noqa: E402


def _run(*argv: str) -> tuple[int, str, str]:
    """跑一次 main(argv)，返回 (退出码, stdout, stderr)。"""
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as exc:  # argparse --help / ap.error 都以 SystemExit 结束
            code = exc.code if isinstance(exc.code, int) else int(bool(exc.code))
    return code, out.getvalue(), err.getvalue()


class TestCliSmoke(unittest.TestCase):
    def test_help_exits_zero(self):
        code, out, _ = _run("--help")
        self.assertEqual(code, 0)
        self.assertIn("plan", out)
        self.assertIn("curve", out)

    def test_plan_help_exits_zero(self):
        code, out, _ = _run("plan", "--help")
        self.assertEqual(code, 0)
        self.assertIn("--demo", out)
        self.assertIn("--tendency", out)

    def test_demo_exits_zero_with_key_fields(self):
        code, out, err = _run("plan", "--demo")
        self.assertEqual(code, 0, err)
        self.assertIn("CBTmin", out)
        self.assertIn("误差预算", out)
        self.assertIn("分型", out)

    def test_demo_tendency_early(self):
        code, out, err = _run("plan", "--demo", "--tendency", "early")
        self.assertEqual(code, 0, err)
        self.assertIn("early", out)

    def test_demo_no_thermal(self):
        code, out, err = _run("plan", "--demo", "--no-thermal")
        self.assertEqual(code, 0, err)
        self.assertIn("行为锚", out)

    def test_plan_without_demo_errors_with_hint(self):
        """--demo 是真实控制：不带它就没有数据输入，必须报错而不是静默用演示数据。"""
        code, out, err = _run("plan")
        self.assertNotEqual(code, 0)
        self.assertEqual(out, "")
        self.assertIn("--demo", err)
        self.assertIn("plan_real.py", err)

    def test_bare_invocation_errors_with_hint(self):
        """不带子命令、不带 --demo 同样给出明确提示（旧版会抛 AttributeError）。"""
        code, _, err = _run()
        self.assertNotEqual(code, 0)
        self.assertIn("--demo", err)


if __name__ == "__main__":
    unittest.main()
