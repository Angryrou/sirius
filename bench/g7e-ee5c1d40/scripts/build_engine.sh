#!/usr/bin/env bash
# Build the engine pinned in ../manifest.json as a separate checkout.
#
#   bash bench/g7e-ee5c1d40/scripts/build_engine.sh /mnt/sirius-data/worktrees/pin-ee5c1d40-main-20261208
#
# Run it from a Sirius clone (this runner checkout). It adds a detached git worktree
# at the pinned commit (fetching it from the manifest repository if needed), checks
# out the documented submodules, verifies them against the manifest, runs
# `pixi run make`, and checks that the replay's preconditions hold afterwards.
set -euo pipefail

dest=${1:?usage: build_engine.sh <engine checkout directory>}
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
manifest="$root/manifest.json"
field() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))
for k in sys.argv[2].split("."): d=d[k]
print(d)' "$manifest" "$1"; }
commit=$(field engine.commit)
repository=$(field engine.repository)

if [[ ! -d $dest ]]; then
    git -C "$root" cat-file -e "$commit^{commit}" 2>/dev/null ||
        git -C "$root" fetch "$repository" "$commit"
    git -C "$root" worktree add --detach "$dest" "$commit"
fi
[[ $(git -C "$dest" rev-parse HEAD) == "$commit" ]] ||
    { echo "$dest is not at $commit" >&2; exit 2; }

# The source quick start's submodule set (docs/README.md at this commit).
git -C "$dest" submodule update --init --depth=1 --jobs 5 \
    duckdb substrait cucascade sirius-duckdb/duckdb sirius-duckdb/extension-ci-tools
python3 - "$manifest" "$dest" <<'EOF'
import json, subprocess, sys
want = json.load(open(sys.argv[1]))["engine"]["submodules"]
for path, sha in want.items():
    got = subprocess.check_output(["git", "-C", sys.argv[2], "rev-parse", f"HEAD:{path}"], text=True).strip()
    if got != sha:
        sys.exit(f"submodule {path} is {got}, manifest pins {sha}")
print(f"submodules match manifest ({len(want)})")
EOF

(cd "$dest" && pixi run make)

for artifact in "$(field engine.extension)" "$(field engine.native_library)"; do
    [[ -f "$dest/$artifact" ]] || { echo "missing $dest/$artifact" >&2; exit 1; }
done
git -C "$dest" diff --quiet HEAD ||
    { echo "$dest has tracked changes; the replay will refuse it" >&2; exit 1; }
echo "engine ready: $dest at ${commit:0:8}"
