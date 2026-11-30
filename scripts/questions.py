"""List open questions addressed to a member (and to-all). Owner: P1.
Usage: python scripts/questions.py p2          (make questions MEMBER=p2)
       python scripts/questions.py new --from p2 --to p3 --title "short title" [--type question]
"""
import argparse
import datetime as dt
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = """---
id: {id}
from: {frm}
to: {to}
type: {type}
status: open
created: {created}
---
# {title}

## Question
(one or two sentences)

## Context
(your task id e.g. P2-04, files, what you observed)

## Proposed answer
(REQUIRED: what you think the answer should be)

## Workaround
(REQUIRED: what you are doing in the meantime so you are not blocked)

## Answer
(owner fills this in, then sets status: answered | declined | superseded)
"""


def parse(path):
    text = open(path, encoding="utf-8").read()
    meta, title = {}, os.path.basename(path)
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    t = re.search(r"^# (.+)$", text, re.M)
    if t:
        title = t.group(1).strip()
    return meta, title


def list_open(member, root):
    found = []
    for box in (f"to-{member}", "to-all"):
        d = os.path.join(root, "questions", box)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".md") or fn.lower() == "readme.md":
                continue
            meta, title = parse(os.path.join(d, fn))
            if meta.get("status", "open") == "open":
                found.append((box, fn, meta, title))
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("member")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--from", dest="frm")
    ap.add_argument("--to")
    ap.add_argument("--title", default="")
    ap.add_argument("--type", default="question", choices=["question", "schema-change", "harness-bug", "info"])
    a = ap.parse_args()

    if a.member == "new":
        if not (a.frm and a.to and a.title):
            sys.exit("new needs --from, --to and --title")
        slug = re.sub(r"[^a-z0-9]+", "-", a.title.lower()).strip("-")[:40]
        now = dt.datetime.now()
        qid = f"{now:%Y%m%d-%H%M}-{a.frm}-to-{a.to}-{slug}"
        d = os.path.join(a.root, "questions", f"to-{a.to}")
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, qid + ".md")
        title = ("SCHEMA-CHANGE: " + a.title) if a.type == "schema-change" and not a.title.startswith("SCHEMA-CHANGE") else a.title
        open(path, "w", encoding="utf-8").write(TEMPLATE.format(
            id=qid, frm=a.frm, to=a.to, type=a.type, created=now.isoformat(timespec="minutes"), title=title))
        print(path)
        return

    items = list_open(a.member.lower(), a.root)
    if not items:
        print(f"No open questions for {a.member}.")
        return
    print(f"{len(items)} open question(s) for {a.member}:\n")
    for box, fn, meta, title in items:
        print(f"- [{meta.get('type', 'question')}] {title}\n    from {meta.get('from', '?')} -> questions/{box}/{fn}")
    print("\nAnswer by editing the '## Answer' section and setting status. Only you edit files in your own inbox.")


if __name__ == "__main__":
    main()
