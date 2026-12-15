"""리뷰 JSONL 읽기·쓰기와 공통 유틸."""

import csv
import hashlib
import json


def iter_reviews(path):
    if not path.exists():
        return
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def author(r):
    return r.get("author") or {}


def hash_id(steamid, salt="srl"):
    """SteamID는 매칭에만 쓰고, 밖으로 나가는 파일에는 이 해시만 남긴다."""
    return hashlib.sha256(f"{salt}:{steamid}".encode()).hexdigest()[:12]


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def write_dicts(path, rows):
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def pct(a, b, digits=3):
    return round(a / b, digits) if b else ""
