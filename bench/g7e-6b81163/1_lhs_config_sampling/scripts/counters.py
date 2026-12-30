# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Record network, spill-disk, host-memory and GPU counters once a second during a run.

counters.csv holds running totals of bytes, so any two rows give the bytes between them.
gpu.dmon is nvidia-smi's own table: percent of time the GPU's cores were busy, core
occupancy, memory use, and PCIe traffic out of and into the GPU in MB/s.
"""
from contextlib import contextmanager
from pathlib import Path
import subprocess
import threading
import time

COLUMNS = "wall_ns,rx_bytes,disk_read_bytes,disk_write_bytes,mem_available_bytes"


def interface():
    """The network interface of the default route."""
    for line in Path("/proc/net/route").read_text().splitlines()[1:]:
        fields = line.split()
        if fields[1] == "00000000":
            return fields[0]
    raise RuntimeError("No default route")


def disk_of(path):
    """The block device that holds a path."""
    source = subprocess.check_output(
        ["findmnt", "-n", "-o", "SOURCE", "--target", str(path)], text=True
    )
    return Path(source.strip()).name


def reading(nic, disk):
    received = Path(f"/sys/class/net/{nic}/statistics/rx_bytes").read_text().strip()
    sectors = next(
        line.split()
        for line in Path("/proc/diskstats").read_text().splitlines()
        if line.split()[2] == disk
    )
    available = next(
        int(line.split()[1]) * 1024
        for line in Path("/proc/meminfo").read_text().splitlines()
        if line.startswith("MemAvailable")
    )
    return received, int(sectors[5]) * 512, int(sectors[9]) * 512, available


@contextmanager
def recorded(output, spill):
    """Record into OUTPUT while the body runs; a resumed run adds to the same files."""
    nic, disk, stop = interface(), disk_of(spill), threading.Event()
    table = output / "counters.csv"
    if not table.exists():
        table.write_text(COLUMNS + "\n")

    def loop():
        with table.open("a", buffering=1) as stream:
            while not stop.is_set():
                row = (time.time_ns(), *reading(nic, disk))
                stream.write(",".join(map(str, row)) + "\n")
                stop.wait(1 - time.time() % 1)

    thread = threading.Thread(target=loop, daemon=True)
    with (output / "gpu.dmon").open("a") as stream:
        gpu = subprocess.Popen(
            ["nvidia-smi", "dmon", "--gpm-metrics=2,3,10,20,21", "-d", "1", "-o", "DT"],
            stdout=stream,
        )
        thread.start()
        try:
            yield
        finally:
            stop.set()
            gpu.terminate()
            gpu.wait()
            thread.join()
