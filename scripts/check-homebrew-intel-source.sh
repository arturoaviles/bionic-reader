#!/usr/bin/env bash
# Use the official core revision recorded by the runner's installed Rust keg,
# not today's unbottled dependency graph. Only for disposable hosted Intel CI.
set -Eeuo pipefail

[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_OS:-} == macOS &&
   ${RUNNER_ARCH:-} == X64 && $(uname -m) == x86_64 ]] || {
  printf 'This check requires a disposable GitHub-hosted Intel macOS runner.\n' >&2
  exit 69
}

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$repo_root"
export HOMEBREW_NO_AUTO_UPDATE=1
brew --version
brew list --versions rust
rust_prefix=$(brew --prefix rust)
rust_receipt="$rust_prefix/INSTALL_RECEIPT.json"
# A missing or non-core receipt is not permission to use arbitrary metadata.
core_revision=$(python3 - "$rust_receipt" <<'PY'
import json
import re
import sys

with open(sys.argv[1], encoding="utf-8") as receipt:
    data = json.load(receipt)
source = data.get("source", {})
revision = source.get("tap_git_head")
if source.get("tap") != "homebrew/core" or not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
    raise SystemExit("Expected an official homebrew/core Rust receipt with an immutable git revision")
if data.get("arch") != "x86_64":
    raise SystemExit("Expected a native Intel Rust keg")
print(revision)
PY
)
export HOMEBREW_NO_INSTALL_FROM_API=1
core_repo=$(brew --repository homebrew/core)
core_url=https://github.com/Homebrew/homebrew-core.git
if [[ -e $core_repo/.git ]]; then
  if [[ -n $(git -C "$core_repo" status --porcelain) ]]; then
    printf 'Refusing to replace a modified Homebrew core checkout.\n' >&2
    exit 73
  fi
else
  mkdir -p "$core_repo"
  git -C "$core_repo" init -q
  git -C "$core_repo" remote add origin "$core_url"
fi
# Fetch from the official repository, never a URL from an installed receipt.
git -C "$core_repo" fetch --depth=1 --no-tags "$core_url" "$core_revision"
git -C "$core_repo" checkout --detach "$core_revision"
[[ $(git -C "$core_repo" rev-parse HEAD) == "$core_revision" ]]
printf 'Using Homebrew core snapshot %s\n' "$core_revision"

# Ensure we really retained the native, installed Homebrew dependency.
"$rust_prefix/bin/rustc" -vV
"$rust_prefix/bin/cargo" --version
[[ $("$rust_prefix/bin/rustc" -vV | sed -n 's/^host: //p') == x86_64-apple-darwin ]]
brew missing rust
HOMEBREW_DEVELOPER=1 brew linkage --test rust

# Keep the real, unmodified formula and Homebrew dependency resolver.
# The source smoke logs a dry-run before the actual install/test/uninstall.
HOMEBREW_CI_CHECK_PLAN=1 scripts/check-homebrew-install.sh --source
