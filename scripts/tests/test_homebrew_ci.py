"""Validate the fail-closed Intel Homebrew snapshot preparation."""

import json
import os
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/check-homebrew-intel-source.sh"


class IntelHomebrewTests(unittest.TestCase):
    def test_requires_hosted_intel(self):
        result = subprocess.run(
            ["bash", str(SCRIPT)],
            env={**os.environ, "GITHUB_ACTIONS": "false"},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 69)
        self.assertIn("requires a disposable", result.stderr)

    def test_rejects_unverified_receipt_before_git(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tools = root / "bin"
            tools.mkdir()
            brew = tools / "brew"
            brew.write_text(
                "#!/bin/bash\n"
                'case "$1" in\n'
                "  --version|list) exit 0;;\n"
                '  --prefix) printf "%s\\n" "$TEST_RUST_PREFIX";;\n'
                '  *) echo "unexpected brew call" >&2; exit 99;;\n'
                "esac\n"
            )
            brew.chmod(0o755)
            uname = tools / "uname"
            uname.write_text("#!/bin/bash\nprintf 'x86_64\\n'\n")
            uname.chmod(0o755)
            git = tools / "git"
            git.write_text("#!/bin/bash\necho 'unexpected git call' >&2\nexit 99\n")
            git.chmod(0o755)
            for source, arch in (
                ({"tap": "other/core", "tap_git_head": "a" * 40}, "x86_64"),
                ({"tap": "homebrew/core", "tap_git_head": "main"}, "x86_64"),
                ({"tap": "homebrew/core"}, "x86_64"),
                ({"tap": "homebrew/core", "tap_git_head": "a" * 40}, "arm64"),
            ):
                with self.subTest(source=source, arch=arch):
                    (root / "INSTALL_RECEIPT.json").write_text(
                        json.dumps({"source": source, "arch": arch})
                    )
                    result = subprocess.run(
                        ["bash", str(SCRIPT)],
                        env={
                            **os.environ,
                            "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}",
                            "GITHUB_ACTIONS": "true",
                            "RUNNER_OS": "macOS",
                            "RUNNER_ARCH": "X64",
                            "TEST_RUST_PREFIX": str(root),
                        },
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(
                        "Expected an official"
                        if arch == "x86_64"
                        else "Expected a native",
                        result.stderr,
                    )
                    self.assertNotIn("unexpected git call", result.stderr)
                    self.assertNotIn("unexpected brew call", result.stderr)


class IntelHomebrewPlanTests(unittest.TestCase):
    formula = "arturoaviles/bionic-reader-homebrew-ci-123/bionic-reader"
    install = f"==> Would install 1 formula:\n{formula} HEAD\n"
    openssl = (
        "==> Would upgrade 1 dependency for bionic-reader:\n"
        "openssl@3 3.6.3 -> 3.6.4\n"
        "==> 1 homebrew/core formula that would build from source\n"
        "openssl@3\n"
    )

    def test_no_dependency_changes_or_openssl_patch(self):
        check = runpy.run_path(str(ROOT / "scripts/check-homebrew-plan.py"))[
            "check_plan"
        ]
        for plan in (self.install, self.install + self.openssl):
            with self.subTest(plan=plan):
                check(plan, self.formula)
                check(plan.replace("==>", "\033[34m==>\033[0m"), self.formula)

    def test_unexpected_changes_are_rejected(self):
        check = runpy.run_path(str(ROOT / "scripts/check-homebrew-plan.py"))[
            "check_plan"
        ]
        for plan in (
            "",
            self.install.replace(self.formula, "different/formula"),
            self.install + self.openssl.replace("openssl@3", "rust"),
            self.install + self.openssl.replace("3.6.4", "3.7.0"),
            self.install + self.openssl.replace("3.6.4", "3.6.2"),
            self.install + self.openssl.replace("Would upgrade", "Would install"),
            self.install + self.openssl.replace("1 dependency", "2 dependencies"),
            self.install + self.openssl.replace("source\nopenssl@3", "source\nllvm"),
            self.install + self.openssl + self.openssl,
            self.install
            + "==> 1 homebrew/core formula that would build from source\nllvm\n",
        ):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                check(plan, self.formula)


if __name__ == "__main__":
    unittest.main()
