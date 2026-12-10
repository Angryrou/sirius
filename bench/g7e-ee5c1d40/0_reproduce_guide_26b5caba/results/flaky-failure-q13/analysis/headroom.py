"""Host-tier headroom over time from Sirius native logs (balanced recipe, 200 GiB tier).

Usage: python3 headroom.py <native log>...  (log paths relative to the runs root)
"""

import re, sys

# HOST downgrade request = allocated - 0.8*capacity  => headroom = 0.2*cap - request
CAP = 200 * 2**30
for f in sys.argv[1:]:
    print(
        "==",
        f.split("/")[1] if "ab-engine" in f else f.split("/")[1],
        f.split("/")[-4][:40],
    )
    out = []
    for l in open(f):
        m = re.search(
            r"^\[\S+ (\S+)\].*\[HOST:0\] memory pressure: requesting downgrade of (\d+) bytes \(monitor request #(\d+)\)",
            l,
        )
        if m:
            req = int(m.group(2))
            hr = 0.2 * CAP - req
            out.append((m.group(1), int(m.group(3)), hr / 2**20))
        m2 = re.search(r"^\[\S+ (\S+)\].*QueryBegin: instance.*SQL: select", l)
        if m2:
            out.append((m2.group(1), "QUERY BEGIN", ""))
    mins = [o for o in out if o[1] != "QUERY BEGIN"]
    # print the first 14 samples and the minimum headroom
    for o in out[:14]:
        print("  ", o)
    if mins:
        mn = min(mins, key=lambda o: o[2])
        print(
            "   min headroom MiB",
            mn,
            " n_zero=",
            sum(1 for o in mins if o[2] <= 0.5),
            "n<=16MiB",
            sum(1 for o in mins if o[2] <= 16),
            "of",
            len(mins),
        )
