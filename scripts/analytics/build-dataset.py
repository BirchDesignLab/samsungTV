#!/usr/bin/env python3
"""Build the publishable TV DNS dataset from the private archive.

  python3 scripts/analytics/build-dataset.py --archive ~/tv-analytics

Thin wrapper: the logic lives in companion/dataset.py (the Companion runs it
after every poll). Writes <archive>/public/<device>.json, one per device in
<archive>/devices.json.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from companion import dataset  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", default="~/tv-analytics")
    ap.add_argument("--categories", default=dataset.CATEGORIES)
    a = ap.parse_args()
    archive = os.path.expanduser(a.archive)
    cats, categorize = dataset.load_categories(a.categories, os.path.join(archive, "categories.override.json"))
    with open(os.path.join(archive, "devices.json"), encoding="utf-8") as f:
        devices = json.load(f)
    for slug, s in dataset.rebuild(archive, devices, cats, categorize).items():
        print(f"{slug}: {s['all']['queries']} queries, {s['all']['blocked']} blocked, {s['all']['days']} days")


if __name__ == "__main__":
    main()
