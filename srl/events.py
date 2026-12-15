"""운영 결정 전후 비교: 결정일 앞뒤 N일 동안 리뷰 수·긍정률이 언어권별로 어떻게 달라졌나.

한계 (보고서에 반드시 함께 적을 것)
  - 전후 비교는 인과가 아니다. 같은 기간에 겹친 다른 결정·외부 사건과 분리되지 않는다.
  - 리뷰 수가 적은 칸(기본 30건 미만)은 표시만 하고 해석하지 않는다.
태깅 결과(tagged_all.json)가 있으면, 표본 중 해당 기간 리뷰로 카테고리 비율 전후도 함께 낸다.
"""

import json
from collections import defaultdict

from .config import to_ts
from .io import iter_reviews, pct, write_csv
from .profile import DEFAULT_LANGS, lang_group


def run(project):
    W = project.events.get("window_days", 14)
    min_n = project.events.get("min_n", 30)
    groups = project.profile.get("lang_groups", DEFAULT_LANGS)
    rows = []
    for d in project.decisions:
        t0 = to_ts(d["date"])
        lo, hi = t0 - W * 86400, t0 + W * 86400
        for g in project.games:
            if d.get("games") and g.slug not in d["games"]:
                continue
            s = defaultdict(lambda: {"b": 0, "bp": 0, "a": 0, "ap": 0})
            for r in iter_reviews(project.raw_path(g)):
                ts = r.get("timestamp_created") or 0
                if not lo <= ts < hi:
                    continue
                side = "b" if ts < t0 else "a"
                up = bool(r.get("voted_up"))
                for k in (lang_group(r.get("language", "other"), groups), "전체"):
                    s[k][side] += 1
                    s[k][side + "p"] += up
            for k, v in sorted(s.items(), key=lambda x: (x[0] != "전체", x[0])):
                pb, pa = pct(v["bp"], v["b"]), pct(v["ap"], v["a"])
                delta = round(pa - pb, 3) if pb != "" and pa != "" else ""
                ok = "" if v["b"] >= min_n and v["a"] >= min_n else "표본 부족"
                rows.append([d["date"], d["name"], g.slug, k, v["b"], pb, v["a"], pa, delta, ok])
    write_csv(project.results_dir / "events_before_after.csv",
              ["결정일", "결정", "game", "언어권", f"전 {W}일 n", "전 긍정률", f"후 {W}일 n", "후 긍정률", "변화", "비고"], rows)
    for r in rows:
        if r[3] == "전체":
            print(f"{r[0]} {r[1]} [{r[2]}] 긍정률 {r[5]} → {r[7]} (n {r[4]}→{r[6]}) {r[9]}")

    tagged = project.work_dir / "tagging" / "tagged_all.json"
    if not tagged.exists():
        return
    T = json.load(tagged.open(encoding="utf-8"))
    codes = [c["code"] for c in project.tagging["codes"]]
    crow = []
    for d in project.decisions:
        t0 = to_ts(d["date"])
        for side, lo, hi in (("전", t0 - W * 86400, t0), ("후", t0, t0 + W * 86400)):
            rs = [r for r in T if (not d.get("games") or r["game"] in d["games"])
                  and lo <= to_ts(r["date"]) < hi and not r["flags"].get("generic")]
            if not rs:
                continue
            row = [d["date"], d["name"], side, len(rs)]
            for c in codes:
                row.append(round(sum(f"{c}-" in r["tags"] for r in rs) / len(rs), 3))
            crow.append(row)
    if crow:
        write_csv(project.results_dir / "events_category_neg.csv",
                  ["결정일", "결정", "전후", "n"] + [f"{c}-" for c in codes], crow)
