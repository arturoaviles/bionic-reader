#!/usr/bin/env bash
# Use the upstream universal macOS release rather than building Homebrew's
# transitive dependencies from source on Intel runners.
set -euo pipefail
[[ $(uname -s) == Darwin ]] || exit 69
destination=${1:?Usage: install-macos-fish.sh DESTINATION}
version=4.10.0
checksum=4d57140838d1f05701c67bce1282c8dde1fc7d1f6ba5693e9dfe8ac14229ceb1
mkdir -p "$destination"
destination=$(cd "$destination" && pwd -P)
temporary=$(mktemp -d)
trap 'rm -rf "$temporary"' EXIT
archive="$temporary/fish.app.zip"
curl --fail --silent --show-error --location --retry 3 \
  "https://github.com/fish-shell/fish-shell/releases/download/$version/fish-$version.app.zip" \
  --output "$archive"
printf '%s  %s\n' "$checksum" "$archive" | shasum -a 256 --check >&2
ditto -x -k "$archive" "$destination"
prefix="$destination/fish-$version.app/Contents/Resources/base/usr/local"
fish="$prefix/bin/fish"
[[ -x $fish && -x $prefix/bin/fish_indent ]]
"$fish" --version >&2
"$fish" --no-config -c 'type -q fish_prompt'
printf '%s\n' "$prefix/bin"
