#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Count the S3 requests that planning makes over a glob of many small Parquet files.

    ENGINE=/path/to/pin-ee5c1d40
    pixi run --manifest-path $ENGINE/pixi.toml python \
      bench/g7e-ee5c1d40/0_reproduce_guide_26b5caba/scripts/count_footer_requests.py \
      --source-dir $ENGINE [--files 1000] [--output FILE.csv]

A local HTTP server stands in for S3: it lists FILES objects, all with the same Parquet
bytes, and logs every request. Each setup of the file-cache ablation runs in a new process
against it: EXPLAIN over the glob twice, then the query itself twice. The counts are exact;
the times are not S3 times, so only the counts are written.

A "whole object" GET asks for bytes 0 to the end, which is what DuckDB's byte cache does
for an object that fits in one of its remote blocks (2 MiB). A "footer probe" is the suffix
range that Sirius reads first.
"""
import argparse
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import parse_qs, unquote, urlsplit
from xml.sax.saxutils import escape

STUDY = Path(__file__).resolve().parents[1]
ABLATION = STUDY / "results/ablation-file-cache"
# name: YAML, extra session SQL
SETUPS = {
    "control": (STUDY / "config/cpu-budget-hot.yaml", ""),
    "footer-cache": (
        STUDY / "config/cpu-budget-hot.yaml",
        "SET parquet_metadata_cache = true",
    ),
    "cache-on": (ABLATION / "efc_on/config/cpu-budget-hot-efc.yaml", ""),
}
KINDS = ("list", "head", "footer probe", "whole object", "other range")
QUERY = "SELECT sum(v), count(*) FROM read_parquet('s3://bucket/small/*.parquet') WHERE k < 5"
STEPS = (
    ("first EXPLAIN", "EXPLAIN " + QUERY),
    ("second EXPLAIN", "EXPLAIN " + QUERY),
    ("first run", QUERY),
    ("second run", QUERY),
)


def serve(data, files):
    """The server and the list it appends (kind, bytes) to."""
    log, lock = [], threading.Lock()
    keys = [f"small/part-{i:05d}.parquet" for i in range(files)]
    known = {key: f'"etag-{i}"' for i, key in enumerate(keys)}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def note(self, kind, size=0):
            with lock:
                log.append((kind, size))

        def key(self):
            return unquote(urlsplit(self.path).path).removeprefix("/bucket/")

        def reply(self, status, body=b"", headers=(), length=None):
            self.send_response(status)
            for name, value in headers:
                self.send_header(name, value)
            self.send_header(
                "Content-Length", str(len(body) if length is None else length)
            )
            self.end_headers()
            self.wfile.write(body)

        def do_HEAD(self):
            self.note("head")
            etag = known.get(self.key())
            if etag is None:
                self.reply(404, length=0)
            else:
                self.reply(
                    200,
                    headers=[("ETag", etag), ("Accept-Ranges", "bytes")],
                    length=len(data),
                )

        def do_GET(self):
            query = parse_qs(urlsplit(self.path).query)
            if "list-type" in query:
                self.listing(query)
                return
            etag = known.get(self.key())
            if etag is None:
                self.reply(404)
                return
            asked = self.headers.get("Range", "")
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", asked)
            if not match:
                first, last, kind = 0, len(data) - 1, "whole object"
            elif not match[1]:
                first = max(0, len(data) - int(match[2]))
                last, kind = len(data) - 1, "footer probe"
            else:
                first = int(match[1])
                last = min(int(match[2] or len(data) - 1), len(data) - 1)
                whole = first == 0 and last == len(data) - 1
                kind = "whole object" if whole else "other range"
            body = data[first : last + 1]
            self.note(kind, len(body))
            headers = [("ETag", etag), ("Accept-Ranges", "bytes")]
            if match:
                headers.append(("Content-Range", f"bytes {first}-{last}/{len(data)}"))
            self.reply(206 if match else 200, body, headers)

        def listing(self, query):
            self.note("list")
            prefix = query.get("prefix", [""])[0]
            start = int(query.get("continuation-token", ["0"])[0])
            names = [k for k in keys if k.startswith(prefix)]
            page = names[start : start + 1000]
            more = start + 1000 < len(names)
            body = (
                '<?xml version="1.0" encoding="UTF-8"?><ListBucketResult>'
                f"<IsTruncated>{str(more).lower()}</IsTruncated>"
                + (
                    f"<NextContinuationToken>{start + 1000}</NextContinuationToken>"
                    if more
                    else ""
                )
                + "".join(
                    f"<Contents><Key>{escape(k)}</Key>"
                    "<LastModified>2026-01-01T00:00:00.000Z</LastModified>"
                    f"<ETag>{escape(known[k])}</ETag><Size>{len(data)}</Size></Contents>"
                    for k in page
                )
                + "</ListBucketResult>"
            )
            self.reply(200, body.encode(), [("Content-Type", "application/xml")])

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 4096

    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, log


def client(engine, port, setup):
    """Runs in the child process: one setup, one line of JSON before each step's end."""
    import duckdb

    extension = engine / (
        "sirius-duckdb/build/release/extension/sirius/sirius.duckdb_extension"
    )
    con = duckdb.connect(
        config={
            "allow_unsigned_extensions": "true",
            "autoinstall_known_extensions": "false",
            "autoload_known_extensions": "false",
        }
    )
    con.execute(f"LOAD '{extension}'")
    con.execute(
        "CREATE SECRET (TYPE SIRIUS_S3, KEY_ID 'key', SECRET 'secret', REGION 'us-east-1', "
        f"ENDPOINT 'http://127.0.0.1:{port}', USE_SSL false)"
    )
    con.execute("SET gpu_execution = true")
    con.execute("SET enable_duckdb_fallback = false")
    if SETUPS[setup][1]:
        con.execute(SETUPS[setup][1])
    print("ready", flush=True)
    for _, sql in STEPS:
        sys.stdin.readline()
        rows = con.execute(sql).fetchall()
        print(json.dumps(str(rows[0]) if sql == QUERY else len(rows)), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--files", type=int, default=1000)
    parser.add_argument(
        "--output", type=Path, default=ABLATION / "footer_cache/small-files.csv"
    )
    parser.add_argument("--client", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    engine = args.source_dir.resolve()
    if args.client:
        client(engine, int(args.client[0]), args.client[1])
        return

    import duckdb

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "small.parquet"
        duckdb.execute(
            "COPY (SELECT i % 100 AS k, i::BIGINT AS v, md5(i::VARCHAR) AS s "
            f"FROM range(15000) t(i)) TO '{path}' (FORMAT PARQUET, COMPRESSION SNAPPY)"
        )
        data = path.read_bytes()
    print(f"{args.files} files of {len(data):,} bytes")
    rows, answers = [], set()
    for setup, (config, _) in SETUPS.items():
        server, log = serve(data, args.files)
        env = {k: v for k, v in os.environ.items() if not k.startswith("SIRIUS_")}
        env.update(
            SIRIUS_CONFIG_FILE=str(config),
            LD_LIBRARY_PATH=f"{engine}/build/release/install/lib64:"
            + env.get("LD_LIBRARY_PATH", ""),
        )
        command = [sys.executable, __file__, "--source-dir", str(engine)]
        child = subprocess.Popen(
            [*command, "--client", str(server.server_port), setup],
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

        def answer():
            for line in child.stdout:
                if line.startswith(("ready", '"')) or line.strip().isdigit():
                    return line.strip()
            raise SystemExit(f"{setup}: the client stopped early")

        answer()
        for step, sql in STEPS:
            log.clear()
            child.stdin.write("\n")
            child.stdin.flush()
            result = answer()
            time.sleep(0.5)  # let the last requests finish logging
            seen = list(log)
            counts = {kind: sum(k == kind for k, _ in seen) for kind in KINDS}
            mb = sum(size for _, size in seen) / 1e6
            rows.append([setup, step, *counts.values(), f"{mb:.1f}"])
            print(f"{setup:15} {step:15} {counts} {mb:,.1f} MB")
            if sql == QUERY:
                answers.add(result)
        child.stdin.close()
        child.wait(timeout=60)
        server.shutdown()
    if len(answers) != 1:
        raise SystemExit(f"The setups returned different answers: {answers}")
    with args.output.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["setup", "step", *(k.replace(" ", "_") for k in KINDS), "mb"])
        writer.writerows(rows)


if __name__ == "__main__":
    main()
