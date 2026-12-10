#!/usr/bin/env bash
# Copy one TPC-H dataset from S3 to local NVMe for `--profile pinned`, whose engine
# cannot pin S3 URIs. The replay later checks every file's size and SHA256 against the
# dataset's manifest.json before pinning; this script only checks sizes.
#
#   bash bench/g7e-ee5c1d40/scripts/stage_host_input.sh \
#     s3://BUCKET/datasets/tpch_sf1000_regenerated/ /mnt/datasets/pinned-inputs/sf1000
set -euo pipefail

source=${1:?usage: stage_host_input.sh <s3 prefix> <local directory>}
dest=${2:?usage: stage_host_input.sh <s3 prefix> <local directory>}
source=${source%/}/
mkdir -p "$dest"

# A private CLI config raises S3 transfer concurrency without touching ~/.aws/config.
config=$(mktemp)
trap 'rm -f "$config"' EXIT
region=$(aws configure get region 2>/dev/null || true)
region=${AWS_REGION:-${region:-us-west-2}}
cat >"$config" <<EOF
[default]
region = $region
s3 =
  max_concurrent_requests = 64
  multipart_chunksize = 64MB
EOF
AWS_CONFIG_FILE=$config aws s3 sync --only-show-errors "$source" "$dest"

aws s3 cp --only-show-errors "${source}manifest.json" "$dest/manifest.json"
python3 - "$dest" <<'EOF'
import json, os, sys
root = sys.argv[1]
files = json.load(open(os.path.join(root, "manifest.json")))["files"]
bad = [f["path"] for f in files
       if os.path.getsize(os.path.join(root, f["path"])) != f["bytes"]]
if bad:
    sys.exit(f"size mismatch: {bad[:5]}")
total = sum(f["bytes"] for f in files)
print(f"staged {len(files)} files, {total / 1e9:.1f} GB, sizes match manifest: {root}")
EOF
