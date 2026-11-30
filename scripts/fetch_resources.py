"""Download the directly-downloadable resources (owner: P1). Heavy files go to resources/ (gitignored).
  python scripts/fetch_resources.py list
  python scripts/fetch_resources.py fetch fha_mtt        # resumable; ~7 GB
  python scripts/fetch_resources.py extract fha_mtt
Roboflow / Kaggle / Mendeley sets need an account or a click: see resources/SOURCES.md section C.
"""
import os
import shutil
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ITEMS = {
    "fha_mtt": {
        "url": "https://zenodo.org/api/records/17518455/files/FHA-MTT_data.rar/content",
        "dest": "resources/videos/fha_mtt/FHA-MTT_data.rar",
        "size_gb": 7.18,
        "license": "CC BY 4.0 (Zenodo 17518455, Wang Bo 2025). Cite the record when you use it.",
    },
}


def path_of(item):
    return os.path.join(ROOT, item["dest"])


def fetch(name):
    item = ITEMS[name]
    dest = path_of(item)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    have = os.path.getsize(dest) if os.path.exists(dest) else 0
    req = urllib.request.Request(item["url"], headers={"User-Agent": "dataset-fetch/1.0"})
    if have:
        req.add_header("Range", f"bytes={have}-")
    print(f"{name}: ~{item['size_gb']} GB, license: {item['license']}")
    try:
        resp = urllib.request.urlopen(req, timeout=60)
    except urllib.error.HTTPError as e:
        if e.code == 416:  # already complete
            print("already downloaded")
            return
        raise
    mode = "ab" if have and resp.status == 206 else "wb"
    done = have if mode == "ab" else 0
    with open(dest, mode) as f:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            print(f"\r  {done / 1e9:.2f} GB", end="", flush=True)
    print(f"\nsaved {dest}")


def extract(name):
    dest = path_of(ITEMS[name])
    out = os.path.join(os.path.dirname(dest), "extracted")
    os.makedirs(out, exist_ok=True)
    for tool, cmd in (("bsdtar", ["bsdtar", "-xf", dest, "-C", out]), ("unar", ["unar", "-o", out, dest]),
                      ("7zz", ["7zz", "x", dest, f"-o{out}"]), ("7z", ["7z", "x", dest, f"-o{out}"])):
        if shutil.which(tool):
            print("extracting with", tool)
            sys.exit(subprocess.call(cmd))
    sys.exit("No extractor found. Install one: brew install unar   (or: apt install unar)")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        for k, v in ITEMS.items():
            print(f"{k}: {v['size_gb']} GB -> {v['dest']}  [{'present' if os.path.exists(path_of(v)) else 'missing'}]")
    elif cmd in ("fetch", "extract") and len(sys.argv) > 2 and sys.argv[2] in ITEMS:
        (fetch if cmd == "fetch" else extract)(sys.argv[2])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
