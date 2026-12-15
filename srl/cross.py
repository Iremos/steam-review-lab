"""교차 리뷰어 분석: 같은 유저(SteamID)가 여러 게임에 남긴 리뷰를 이어 이동·평가 변화·복귀를 본다.

읽는 법 (지난 분석에서 정한 규칙)
  - 건수가 아니라 비율로 읽는다. 리뷰를 쓰는 열성 유저 기준이라 하한값이다.
  - '이동'은 B를 A보다 나중에 리뷰한 경우만 센다.
  - 'A로 복귀' = A의 마지막 플레이가 B의 마지막 플레이보다 나중인 경우.
SteamID는 매칭에만 쓰고, 출력에는 해시만 남긴다. 리뷰 원문 짝은 work/ 아래(커밋 금지)에 둔다.
"""

import json
from itertools import product

from .config import ts_day
from .io import author, hash_id, iter_reviews, pct, write_csv

TEXT_PAIRS_LIMIT = 300
MIN_TEXT_LEN = 30


def _load(path):
    users = {}
    for r in iter_reviews(path):
        a = author(r)
        sid = a.get("steamid")
        if not sid:
            continue
        users[sid] = {
            "up": bool(r.get("voted_up")),
            "ts": r.get("timestamp_created") or 0,
            "last": a.get("last_played") or 0,
            "pt_h": (a.get("playtime_forever") or 0) / 60,
            "lang": r.get("language"),
            "text": r.get("review") or "",
        }
    return users


def run(project):
    games = {}
    for g in project.games:
        u = _load(project.raw_path(g))
        if u:
            games[g.slug] = u
            print(f"{g.slug}: 리뷰어 {len(u)}명")
    names = sorted(games, key=lambda s: -len(games[s]))
    sets = {s: set(u) for s, u in games.items()}
    R = project.results_dir

    write_csv(R / "cross_overlap_counts.csv", ["A \\ B"] + names,
              [[a] + [len(sets[a] & sets[b]) if a != b else len(sets[a]) for b in names] for a in names])
    write_csv(R / "cross_overlap_share.csv", ["A 리뷰어 중 B에도 리뷰한 비율"] + names,
              [[a] + [pct(len(sets[a] & sets[b]), len(sets[a]), 4) if a != b else "" for b in names] for a in names])

    detail = []
    text_path = project.work_dir / "cross_pairs_reviews.jsonl"
    with text_path.open("w", encoding="utf-8") as tout:
        for pr in project.pairs:
            a, b = pr["a"], pr["b"]
            if a not in games or b not in games:
                continue
            common = sets[a] & sets[b]
            n = len(common)
            if not n:
                continue
            A, B = games[a], games[b]
            moved = [s for s in common if A[s]["ts"] < B[s]["ts"]]
            combo = {k: 0 for k in product([True, False], repeat=2)}
            for s in moved:
                combo[(A[s]["up"], B[s]["up"])] += 1
            m = len(moved)
            neg_a = [s for s in moved if not A[s]["up"]]
            returned = [s for s in moved if A[s]["last"] and A[s]["last"] > B[s]["last"]]
            returned_neg = [s for s in neg_a if A[s]["last"] and A[s]["last"] > B[s]["last"]]
            longer_b = [s for s in moved if B[s]["pt_h"] > A[s]["pt_h"]]
            langs = {}
            for s in moved:
                langs[A[s]["lang"]] = langs.get(A[s]["lang"], 0) + 1
            top = ", ".join(f"{k}:{v / m:.0%}" for k, v in sorted(langs.items(), key=lambda x: -x[1])[:3]) if m else ""
            detail.append([
                a, b, pr.get("note", ""), n, pct(n, len(sets[a]), 4), m,
                pct(combo[(False, True)], m), pct(combo[(True, True)], m),
                pct(combo[(True, False)], m), pct(combo[(False, False)], m),
                pct(len(returned), m), pct(len(returned_neg), len(neg_a)), pct(len(longer_b), m), top,
            ])
            saved = 0
            for s in sorted(moved, key=lambda s: (A[s]["up"], -len(A[s]["text"]))):
                ua, ub = A[s], B[s]
                if len(ua["text"]) < MIN_TEXT_LEN or len(ub["text"]) < MIN_TEXT_LEN:
                    continue
                tout.write(json.dumps({
                    "pair": f"{a}->{b}", "user": hash_id(s), "lang": ua["lang"],
                    "a_up": ua["up"], "a_date": ts_day(ua["ts"]), "a_playtime_h": round(ua["pt_h"], 1),
                    "a_last_played": ts_day(ua["last"]) if ua["last"] else "", "a_review": ua["text"],
                    "b_up": ub["up"], "b_date": ts_day(ub["ts"]), "b_playtime_h": round(ub["pt_h"], 1),
                    "b_last_played": ts_day(ub["last"]) if ub["last"] else "", "b_review": ub["text"],
                }, ensure_ascii=False) + "\n")
                saved += 1
                if saved >= TEXT_PAIRS_LIMIT:
                    break

    header = ["A", "B", "비고", "겹치는 리뷰어", "A 대비 비율", "이동(A 먼저 리뷰)",
              "A비추→B추천", "둘다 추천", "A추천→B비추", "둘다 비추",
              "A로 복귀(전체)", "A로 복귀(A 비추 중)", "B를 더 오래 플레이", "언어 상위3"]
    write_csv(R / "cross_pairs_detail.csv", header, detail)
    for row in detail:
        print(dict(zip(header, row)))
    print(f"저장: {R / 'cross_pairs_detail.csv'} / 원문 짝(커밋 금지): {text_path}")
