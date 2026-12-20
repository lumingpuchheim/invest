"""The production network: what goes into what. Look here before reading a manual again.

    python network.py transformer          what goes into it, all the way down
    python network.py --used-in "epoxy resin"   what it goes into, all the way up
    python network.py --shared             inputs used by more than one product
    python network.py --todo               links without a source, and where branches end
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    with open(HERE / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


links, info = read("links.csv"), {r["product"]: r for r in read("products.csv")}
down, up = defaultdict(list), defaultdict(list)
for l in links:
    down[l["product"]].append(l)
    up[l["input"]].append(l)


def check():
    bad, seen = [], set()
    for n, l in enumerate(links, 2):
        key = (l["product"], l["input"])
        if key in seen:
            bad.append(f"line {n}: double {key}")
        seen.add(key)
        if l["role"] not in ("part", "material", "machine"):
            bad.append(f"line {n}: role {l['role']!r}")
        if l["status"] not in ("checked", "assumed") or (l["status"] == "checked") != bool(l["source"]):
            bad.append(f"line {n}: 'checked' needs a source, 'assumed' has none")
    for p in info:
        if p not in down and p not in up:
            bad.append(f"products.csv: {p!r} is in no link (spelling?)")
    if bad:
        sys.exit("Errors in the files:\n  " + "\n  ".join(bad))


def note(name):
    r = info.get(name, {})
    bits = [r.get("makers") and f"makers: {r['makers']}", r.get("wait") and f"wait: {r['wait']}",
            r.get("swap") and f"swap: {r['swap']}"]
    return "  | " + "; ".join(b for b in bits if b) if any(bits) else ""


def tree(name, table, side, depth=0, path=()):
    for l in table[name]:
        x = l[side]
        mark = "" if l["status"] == "checked" else "  [assumed]"
        print("   " * depth + f"- {x} ({l['role']}){mark}{note(x)}")
        if x not in path:
            tree(x, table, side, depth + 1, path + (x,))


def main(a):
    check()
    if not a:
        print(__doc__, "\nProducts split so far:", ", ".join(sorted(down)))
    elif a[0] == "--shared":
        for x, ls in sorted(up.items(), key=lambda t: -len(t[1])):
            if len(ls) > 1:
                print(f"{x}: {', '.join(l['product'] for l in ls)}")
    elif a[0] == "--todo":
        print("Links without a source:")
        for l in links:
            if l["status"] == "assumed":
                print(f"  {l['product']} <- {l['input']}")
        print("Not split further yet:", ", ".join(sorted(x for x in up if x not in down)))
    else:
        rev = a[0] == "--used-in"
        name = " ".join(a[1:] if rev else a)
        table = up if rev else down
        if name not in table:
            sys.exit(f"{name!r} is not in the network yet.")
        print(name + note(name))
        tree(name, table, "product" if rev else "input", 1, (name,))


main(sys.argv[1:])
