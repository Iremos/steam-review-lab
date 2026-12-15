"""AI 태깅용 층화 표본 추출과 작업 파일 분할.

설정의 sampling.groups 에 그룹을 정의한다. balance: language(기본)면 그룹 안에서 언어별로 고르게,
balance: none이면 실제 분포대로 무작위로 뽑는다.
  - type: reviews (기본)  game, voted_up, date_from/date_to, exclude_from/exclude_to, playtime_min_h/max_h, languages, n
  - type: movers          pair: {a, b}, n (쌍 수) — cross 단계의 원문 짝에서 'A 비추 → B 추천'만 뽑아
                          name_A / name_B 두 그룹으로 넣는다

출력 (모두 work/ 아래, 리뷰 원문 포함 → 커밋 금지)
  tagging/sample.json         전체 표본 (idx, group, game, language, voted_up, playtime_h, date, review)
  tagging/chunks/pilot.txt    먼저 태깅하고 사람이 전수 검토할 파일럿
  tagging/chunks/chunk_N.txt  병렬 태깅용 본 표본
  tagging/chunks/verify.txt   파일럿 중 일부 — 다른 작업자(다른 AI)가 원본 태그를 보지 않고 다시 태깅
"""

import json
import random
from collections import defaultdict

from .config import to_ts, ts_day
from .io import author, iter_reviews


def _clean(text):
    return " ".join((text or "").replace("|", "/").split())


def _match(r, grp):
    if "voted_up" in grp and bool(r.get("voted_up")) != grp["voted_up"]:
        return False
    ts = r.get("timestamp_created") or 0
    if grp.get("date_from") and ts < to_ts(grp["date_from"]):
        return False
    if grp.get("date_to") and ts > to_ts(grp["date_to"], end=True):
        return False
    if grp.get("exclude_from") and to_ts(grp["exclude_from"]) <= ts <= to_ts(grp["exclude_to"], end=True):
        return False
    h = (author(r).get("playtime_at_review") or 0) / 60
    if grp.get("playtime_min_h") is not None and h < grp["playtime_min_h"]:
        return False
    if grp.get("playtime_max_h") is not None and h >= grp["playtime_max_h"]:
        return False
    return True


def _balanced(items, n, key, rng):
    by = defaultdict(list)
    for it in items:
        by[key(it)].append(it)
    for v in by.values():
        rng.shuffle(v)
    out, keys = [], sorted(by)
    while len(out) < n and any(by[k] for k in keys):
        for k in keys:
            if by[k] and len(out) < n:
                out.append(by[k].pop())
    return out


def run(project):
    cfg = project.sampling
    rng = random.Random(cfg.get("seed", 42))
    min_len = cfg.get("min_len", 40)
    langs = cfg.get("languages")
    cache = {}

    def reviews_of(slug):
        if slug not in cache:
            cache[slug] = [r for r in iter_reviews(project.raw_path(project.game(slug)))
                           if len(r.get("review") or "") >= min_len and (not langs or r.get("language") in langs)]
        return cache[slug]

    rows = []
    for grp in cfg.get("groups", []):
        if grp.get("type") == "movers":
            a, b = grp["pair"]["a"], grp["pair"]["b"]
            pairs = [json.loads(l) for l in (project.work_dir / "cross_pairs_reviews.jsonl").open(encoding="utf-8")]
            pairs = [p for p in pairs if p["pair"] == f"{a}->{b}" and not p["a_up"] and p["b_up"]]
            pick = _balanced(pairs, grp["n"], lambda p: p["lang"], rng)
            for p in pick:
                for side, slug in (("a", a), ("b", b)):
                    rows.append({"group": f"{grp['name']}_{side.upper()}", "game": slug, "language": p["lang"],
                                 "voted_up": p[f"{side}_up"], "playtime_h": p[f"{side}_playtime_h"],
                                 "date": p[f"{side}_date"], "user": p["user"], "review": p[f"{side}_review"]})
            print(f"{grp['name']}: {len(pick)}쌍")
            continue
        pool = [r for r in reviews_of(grp["game"]) if _match(r, grp)
                and (not grp.get("languages") or r.get("language") in grp["languages"])]
        if grp.get("balance", cfg.get("balance", "language")) == "language":
            pick = _balanced(pool, grp["n"], lambda r: r.get("language"), rng)
        else:
            pick = rng.sample(pool, min(grp["n"], len(pool)))
        for r in pick:
            rows.append({"group": grp["name"], "game": grp["game"], "language": r.get("language"),
                         "voted_up": bool(r.get("voted_up")),
                         "playtime_h": round((author(r).get("playtime_at_review") or 0) / 60, 1),
                         "date": ts_day(r.get("timestamp_created") or 0),
                         "recommendationid": r.get("recommendationid"), "review": r.get("review")})
        print(f"{grp['name']}: 후보 {len(pool)}건 → {len(pick)}건")

    rng.shuffle(rows)
    for i, r in enumerate(rows):
        r["idx"] = i

    out = project.work_dir / "tagging"
    chunks = out / "chunks"
    chunks.mkdir(parents=True, exist_ok=True)
    (out / "out").mkdir(exist_ok=True)
    json.dump(rows, (out / "sample.json").open("w", encoding="utf-8"), ensure_ascii=False)

    def line(r):
        return f"{r['idx']}|{r['group']}|{r['language']}|{'+' if r['voted_up'] else '-'}|{r['playtime_h']}h|{_clean(r['review'])}"

    pilot_n = cfg.get("pilot_n", 200)
    pilot, main = rows[:pilot_n], rows[pilot_n:]
    (chunks / "pilot.txt").write_text("\n".join(map(line, pilot)) + "\n", encoding="utf-8")
    k = cfg.get("chunks", 8)
    for c in range(k):
        part = main[c::k]
        (chunks / f"chunk_{c}.txt").write_text("\n".join(map(line, part)) + "\n", encoding="utf-8")
    vn = min(cfg.get("verify_n", 200), len(pilot))
    ver = sorted(rng.sample(pilot, vn), key=lambda r: r["idx"])
    (chunks / "verify.txt").write_text("\n".join(map(line, ver)) + "\n", encoding="utf-8")
    print(f"표본 {len(rows)}건 = 파일럿 {len(pilot)} + 본 {len(main)} ({k}개 분할), 검증 {vn}건 → {out}")
