"""기초 프로파일: 언어·월·플레이타임·운영 결정 구간별 건수, 긍정률, 잔존 대리 지표.

잔존 대리 지표 (DAU는 외부에서 볼 수 없으므로 리뷰어 기록으로 근사)
  kept_playing : 리뷰 작성 후에도 1시간 이상 더 플레이한 비율 (playtime_forever - playtime_at_review)
  active_30d   : 데이터 기준일(가장 최근 기록) 30일 이내에 플레이한 비율 (last_played)
리뷰를 쓴 사람만의 기록이므로 '열성 유저 기준의 하한·경향'으로만 읽는다.
"""

import bisect
from collections import defaultdict

from .config import to_ts, ts_month
from .io import author, iter_reviews, pct, write_csv

DEFAULT_LANGS = ["english", "schinese", "tchinese", "japanese", "koreana", "russian"]
DEFAULT_BINS = [2, 10, 50]          # 시간 경계 → <2h, 2-10h, 10-50h, 50h+


def lang_group(lang, groups):
    if isinstance(groups, dict):
        return groups.get(lang, groups.get("_other", "other"))
    return lang if lang in groups else "other"


def playtime_bin(minutes, bins):
    h = (minutes or 0) / 60
    for b in bins:
        if h < b:
            return f"<{b}h" if b == bins[0] else f"{_prev(bins, b)}-{b}h"
    return f"{bins[-1]}h+"


def _prev(bins, b):
    return bins[bins.index(b) - 1]


class Phases:
    """운영 결정 타임라인 → 각 리뷰가 속한 구간 이름 (가장 최근에 지난 결정)."""

    def __init__(self, decisions, slug):
        ds = [d for d in decisions if not d.get("games") or slug in d["games"]]
        ds = sorted(ds, key=lambda d: str(d["date"]))
        self.ts = [to_ts(d["date"]) for d in ds]
        self.names = [f"{d['date']} {d['name']}" for d in ds]

    def __call__(self, ts):
        i = bisect.bisect_right(self.ts, ts) - 1
        return self.names[i] if i >= 0 else "(첫 결정 이전)"

    def __bool__(self):
        return bool(self.ts)


def run(project):
    cfg = project.profile
    groups = cfg.get("lang_groups", DEFAULT_LANGS)
    bins = cfg.get("playtime_bins_h", DEFAULT_BINS)
    active_days = cfg.get("active_days", 30)

    by_lang, by_month, by_pt, by_phase = (defaultdict(lambda: defaultdict(int)) for _ in range(4))
    summary = []

    for g in project.games:
        path = project.raw_path(g)
        reviews = list(iter_reviews(path))
        if not reviews:
            print(f"{g.slug}: 원본 없음 ({path})")
            continue
        ref = max(max(r.get("timestamp_created") or 0, author(r).get("last_played") or 0) for r in reviews)
        active_cut = ref - active_days * 86400
        phases = Phases(project.decisions, g.slug)

        for r in reviews:
            a = author(r)
            up = bool(r.get("voted_up"))
            ts = r.get("timestamp_created") or 0
            lg = lang_group(r.get("language", "other"), groups)
            kept = (a.get("playtime_forever") or 0) - (a.get("playtime_at_review") or 0) >= 60
            active = (a.get("last_played") or 0) >= active_cut
            keys = [
                (by_lang, (g.slug, lg)),
                (by_month, (g.slug, ts_month(ts))),
                (by_pt, (g.slug, playtime_bin(a.get("playtime_at_review"), bins))),
            ]
            if phases:
                keys += [(by_phase, (g.slug, phases(ts), lg)), (by_phase, (g.slug, phases(ts), "전체"))]
            for table, k in keys:
                s = table[k]
                s["n"] += 1
                s["pos"] += up
                s["kept"] += kept
                s["active"] += active
                s["refunded"] += bool(r.get("refunded"))
                s["ea"] += bool(r.get("written_during_early_access"))
                s["steam_purchase"] += bool(r.get("steam_purchase"))
        pos = sum(bool(r.get("voted_up")) for r in reviews)
        summary.append([g.slug, g.role, len(reviews), pct(pos, len(reviews))])
        print(f"{g.slug}: {len(reviews)}건, 긍정률 {pos / len(reviews):.1%}")

    cols = ["n", "pos_rate", "kept_playing", "active_recent", "early_access", "steam_purchase", "refunded"]

    def rows(table, nkey):
        out = []
        for k, s in sorted(table.items()):
            out.append(list(k) + [s["n"], pct(s["pos"], s["n"]), pct(s["kept"], s["n"]), pct(s["active"], s["n"]),
                                  pct(s["ea"], s["n"]), pct(s["steam_purchase"], s["n"]), s["refunded"]])
        return out

    R = project.results_dir
    write_csv(R / "summary.csv", ["game", "role", "n", "pos_rate"], summary)
    write_csv(R / "profile_by_lang.csv", ["game", "language"] + cols, rows(by_lang, 2))
    write_csv(R / "profile_by_month.csv", ["game", "month"] + cols, rows(by_month, 2))
    write_csv(R / "profile_by_playtime.csv", ["game", "playtime_at_review"] + cols, rows(by_pt, 2))
    if by_phase:
        write_csv(R / "profile_by_phase.csv", ["game", "phase", "language"] + cols, rows(by_phase, 3))
    print(f"저장: {R}")
