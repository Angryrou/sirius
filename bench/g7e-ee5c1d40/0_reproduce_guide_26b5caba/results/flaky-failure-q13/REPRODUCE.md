# Reproduce: a host-memory shortage retried as a GPU OOM (Sirius `ee5c1d40`)

A pinned `lineitem` fills an 864 MiB host tier to its last MiB; a scan of `orders` then needs
1 MiB of host memory it did not reserve. That failure is retried 100 times as a GPU OOM, the
GPU reservation doubling each time. Local, TPC-H SF1, no S3; about 12 s.

```bash
export SIRIUS=/path/to/sirius                  # a checkout built at ee5c1d40 (pixi run make)
DUCKDB=$SIRIUS/sirius-duckdb/build/release/duckdb
mkdir -p host-oom && cd host-oom

# Once: SF1 orders and lineitem from DuckDB's own TPC-H generator.
"$DUCKDB" gen.duckdb -c "INSTALL tpch; LOAD tpch; CALL dbgen(sf = 1)"
for t in orders lineitem; do
  mkdir -p data/$t && "$DUCKDB" gen.duckdb -c "COPY $t TO 'data/$t/part.0.parquet' (FORMAT parquet)"
done

# Each attempt: a fresh process, killed after 15 minutes whatever happens.
timeout --foreground -s KILL 15m "$SIRIUS/.pixi/envs/default/bin/python"
```

```python
import duckdb, os
open("host.yaml", "w").write("sirius:\n  memory:\n    host:\n      capacity_bytes: 864Mi\n")
os.environ.update(SIRIUS_CONFIG_FILE=os.path.abspath("host.yaml"), SIRIUS_LOG_DIR=os.path.abspath("logs"))
con = duckdb.connect(config={"allow_unsigned_extensions": "true"})
con.execute(f"LOAD '{os.environ['SIRIUS']}/sirius-duckdb/build/release/extension/sirius/sirius.duckdb_extension'")
con.execute("SET enable_duckdb_fallback = false")
con.execute("CALL pin_table('data/lineitem/*.parquet', tier='host', name='lineitem', compression=false)").fetchall()
con.execute("SELECT sum(o_custkey) FROM read_parquet('data/orders/*.parquet')").fetchall()
```

The last line raises, about 6 s after it starts:

```text
_duckdb.Error: Sirius GPU execution failed: GPU pipeline task exceeded maximum retry limit (100) for original task 0: OOM at operator GPU_SCAN (index 0)
```

`grep -E 'host_pool|Not enough free blocks|OOM at operator' logs/sirius_*.log` shows why:

1. After the pin, `host_pool … allocated=` is 863 MiB of the 864 MiB tier.
2. `GPU_SCAN … threw … Not enough free blocks … total_bytes: 1048576`: the scan's unreserved
   1 MiB host allocation fails.
3. `OOM at operator GPU_SCAN … requested 0 bytes … reservation N bytes`, 100 times, with N
   doubling from 97 MB to the GPU's limit, about 96,900 MB.

What each setting is for:

- `capacity_bytes` is the only config. The host tier has no SQL, `connect()` or environment
  setting: Sirius reads it at `LOAD` from the file `SIRIUS_CONFIG_FILE` names, so the session
  writes that file first.
- `compression=false`: a compressed pin reserves its full size first, so it cannot fill the tier.
- `enable_duckdb_fallback = false`: with fallback on, the query falls back to the CPU and
  succeeds, and the bug shows only in the log.
- If `allocated` after the pin is not 1 MiB below the capacity (other data or another build),
  lower `capacity_bytes` until it is. With 2 MiB left the scan fails with a correctly reported
  host `bad_alloc`; with 3 MiB it passes.

For more detail, add `SIRIUS_LOG_LEVEL="debug"` to `os.environ.update`. Ctrl-C interrupts the
query; ending the process frees the GPU memory and the pinned tier. Every run is listed in
[analysis/reproduce-runs.md](analysis/reproduce-runs.md).

P.S. Earlier releases fail the same way: DuckDB v2.0.1 with its Sirius release
(`INSTALL sirius`, `e6a43ebc`) gives the same error at the same 864 MiB edge.
