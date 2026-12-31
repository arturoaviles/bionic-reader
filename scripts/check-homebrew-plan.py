#!/usr/bin/env python3
"""Bound the Intel source smoke to the installed Rust dependency snapshot."""

import re
import sys


def check_plan(plan: str, formula: str) -> None:
    lines = [
        text.strip()
        for line in plan.splitlines()
        if (text := re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line)).strip()
    ]
    requested = [
        i
        for i, line in enumerate(lines)
        if "Would install" in line and "formula:" in line
    ]
    if (
        len(requested) != 1
        or lines[requested[0]] != "==> Would install 1 formula:"
        or requested[0] + 1 >= len(lines)
        or lines[requested[0] + 1] != f"{formula} HEAD"
    ):
        raise ValueError("Expected a real Homebrew HEAD formula install plan")

    dependencies = [
        i
        for i, line in enumerate(lines)
        if re.search(r"Would (?:install|upgrade) \d+ dependenc", line)
    ]
    source_builds = [
        i
        for i, line in enumerate(lines)
        if "homebrew/core" in line and "would build from source" in line
    ]
    if not dependencies and not source_builds:
        return

    # The hosted image's Rust receipt can be newer than its installed OpenSSL
    # patch. The real Intel plan reported only 3.6.3 -> 3.6.4. Let Homebrew
    # perform such a bounded patch upgrade; never permit a Rust/LLVM rebuild.
    if (
        len(dependencies) != 1
        or not re.fullmatch(
            r"==> Would upgrade 1 dependency for bionic-reader:", lines[dependencies[0]]
        )
        or dependencies[0] + 1 >= len(lines)
        or len(source_builds) > 1
    ):
        raise ValueError("Unexpected dependency changes in Intel source install plan")

    upgrade = re.fullmatch(
        r"openssl@3\s+(3\.\d+)\.(\d+)\s+->\s+(3\.\d+)\.(\d+)",
        lines[dependencies[0] + 1],
    )
    if (
        upgrade is None
        or upgrade[1] != upgrade[3]
        or int(upgrade[2]) >= int(upgrade[4])
    ):
        raise ValueError("Only an OpenSSL 3 patch upgrade is allowed on Intel")

    if source_builds and (
        lines[source_builds[0]]
        != "==> 1 homebrew/core formula that would build from source"
        or source_builds[0] + 1 >= len(lines)
        or lines[source_builds[0] + 1] != "openssl@3"
    ):
        raise ValueError("Unexpected Homebrew core source rebuild on Intel")


if __name__ == "__main__":
    try:
        check_plan(sys.stdin.read(), sys.argv[1])
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print(
        "Intel Homebrew source plan is bounded to the installed native Rust snapshot."
    )
