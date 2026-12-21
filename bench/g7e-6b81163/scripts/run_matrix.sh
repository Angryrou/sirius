#!/usr/bin/env bash
# Run replay cells one after another (the GPU is exclusive) and keep going past a
# failed cell. One run directory holds a whole campaign:
#
#   <run-dir>/run.json                 study, engine, inputs, runner commit, requested cells
#   <run-dir>/status.tsv               one line per finished cell
#   <run-dir>/sf<SF>-<profile>/        full replay output (logs, Quent traces, answers)
#   <run-dir>/sf<SF>-<profile>.console.log
#
#   STUDY=0_reproduce_20261216_guide_13470d33 \
#   ENGINE=/mnt/sirius-data/worktrees/pin-6b81163-main-20261221 \
#   INPUT_TEMPLATE='s3://BUCKET/datasets/tpch_sf{sf}_regenerated/' \
#   HOST_INPUT_TEMPLATE='/mnt/datasets/pinned-inputs/sf{sf}' \
#     bash bench/g7e-6b81163/scripts/run_matrix.sh \
#       /mnt/sirius-data/runs/g7e-6b81163-20261221 100:cold 100:hot 100:pinned
#
# REPLAY_ARGS adds replay options to every cell, e.g. REPLAY_ARGS='--queries 1,6'.
set -uo pipefail

run_dir=${1:?usage: run_matrix.sh <run-dir> <sf:profile>...}
shift
: "${STUDY:?set STUDY to a study folder, for example 0_reproduce_20261216_guide_13470d33}"
: "${ENGINE:?set ENGINE to the built engine checkout}"
: "${INPUT_TEMPLATE:?set INPUT_TEMPLATE, with {sf} for the scale factor}"
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
mkdir -p "$run_dir"
status="$run_dir/status.tsv"

python3 - "$run_dir/run.json" "$STUDY" "$ENGINE" "$INPUT_TEMPLATE" "${HOST_INPUT_TEMPLATE:-}" \
    "${REPLAY_ARGS:-}" "$(git -C "$here" rev-parse HEAD)" "$@" <<'EOF'
import json, os, subprocess, sys
from datetime import datetime, timezone
path, study, engine, inputs, host, extra, runner, *cells = sys.argv[1:]
record = json.load(open(path)) if os.path.exists(path) else {"invocations": []}
record["invocations"].append({
    "started_utc": datetime.now(timezone.utc).isoformat(),
    "study": study,
    "engine": os.path.realpath(engine),
    "engine_commit": subprocess.check_output(["git", "-C", engine, "rev-parse", "HEAD"], text=True).strip(),
    "input_template": inputs,
    "host_input_template": host or None,
    "replay_args": extra or None,
    "runner_commit": runner,
    "cells": cells,
})
json.dump(record, open(path, "w"), indent=2)
EOF

for cell in "$@"; do
    sf=${cell%%:*}
    profile=${cell#*:}
    name="sf$sf-$profile"
    args=(--study "$STUDY" --sf "$sf" --profile "$profile" --source-dir "$ENGINE"
        --input "${INPUT_TEMPLATE//\{sf\}/$sf}" --output "$run_dir/$name")
    if [[ $profile == pinned ]]; then
        : "${HOST_INPUT_TEMPLATE:?set HOST_INPUT_TEMPLATE for pinned cells}"
        args+=(--host-input "${HOST_INPUT_TEMPLATE//\{sf\}/$sf}")
    fi
    # shellcheck disable=SC2206  # REPLAY_ARGS is a deliberate word-split list.
    args+=(${REPLAY_ARGS:-})
    start=$(date -u +%FT%TZ)
    echo "[$start] start $name"
    bash "$here/replay.sh" "${args[@]}" >"$run_dir/$name.console.log" 2>&1
    code=$?
    end=$(date -u +%FT%TZ)
    printf '%s\tsf=%s\tprofile=%s\texit=%s\tstart=%s\tend=%s\n' \
        "$name" "$sf" "$profile" "$code" "$start" "$end" >>"$status"
    echo "[$end] end   $name exit=$code"
done
