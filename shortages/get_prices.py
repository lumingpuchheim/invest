"""Downloads the US producer prices (BLS) into data/cache/bls/. No registration needed.
The BLS asks automatic downloads to give a contact address; the one in fetch_reports.py is used."""
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "cache" / "bls"
BASE = "https://download.bls.gov/pub/time.series/"
WANTED = re.compile(r"^(wp|pc)\.(data\..+|series|item|group|product|industry)$")


def contact():
    text = (ROOT / "fetch_reports.py").read_text(encoding="utf-8")
    return re.search(r'^SEC_USER_AGENT\s*=\s*"([^"]+)"', text, re.M).group(1)


def get(url, agent):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": agent})
            with urllib.request.urlopen(req, timeout=180) as r:
                data = r.read()
                size = r.headers.get("Content-Length")
                if size and int(size) != len(data):
                    raise OSError("download was cut off")
                return data
        except OSError as e:
            if attempt == 2:
                raise
            print("   trying again:", e)
            time.sleep(5)


def main(base=BASE):
    agent = contact()
    OUT.mkdir(parents=True, exist_ok=True)
    done = OUT / "DONE.txt"
    if done.exists():
        done.write_text("", encoding="utf-8")
    total = 0
    for survey in ("wp", "pc"):
        page = get(f"{base}{survey}/", agent).decode("utf-8", "replace")
        names = sorted({n for n in re.findall(r'href="[^"]*?([^"/]+)"', page, re.I) if WANTED.match(n)})
        if not names:
            raise RuntimeError(f"no files found in the {survey} folder")
        for name in names:
            print("  ", name, flush=True)
            data = get(f"{base}{survey}/{name}", agent)
            (OUT / name).write_bytes(data)
            total += len(data)
            time.sleep(0.5)
    done.write_text(f"complete {time.strftime('%Y-%m-%d %H:%M')}, {total / 1e6:.0f} MB\n", encoding="utf-8")
    print(f"\nDone: {total / 1e6:.0f} MB. Go back to the chat and write: done")


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except Exception as e:
        print("\nIt did not work:", e)
        (OUT / "ERROR.txt").write_text(str(e), encoding="utf-8") if OUT.exists() else None
        sys.exit(1)
