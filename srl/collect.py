"""스팀 리뷰 수집 (공식 IUserReviewsService/GetAppReviews).

- 최신순으로 cursor를 끝까지 넘기며 수집하고, 끊겨도 같은 명령으로 이어받는다.
- 429(호출 한도)나 네트워크 오류는 점점 오래 기다렸다 재시도한다. 프록시·IP 우회는 하지 않는다.
- 게임별 옵션(설정 파일): purchase_type, languages, date_from/date_to, sample_every_days, max

주의: purchase_type 기본값은 API 기본(스팀 구매자만)이다. 무료 게임은 반드시 "all"로 둘 것
      (기본값이면 리뷰가 0건으로 나온다).
"""

import json
import logging
import os
import random
import sys
import time
from datetime import datetime, timedelta

import requests

from .config import to_ts
from .io import iter_reviews

ENDPOINT = "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/"
BASE_DELAY = 2.0
JITTER = 1.0
BACKOFF_START = 60
BACKOFF_MAX = 15 * 60
MAX_CONSECUTIVE_FAILS = 12
TIMEOUT = 30
FILTER_RECENT = 1


class Stop(Exception):
    pass


def _setup_logging(project):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(project.raw_dir / "collector.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def _load_state(path):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"cursor": "*", "collected": 0, "done": False, "query_summary": None}


def _save_state(path, state):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _payload(game, cursor, date_range):
    p = {
        "appid": game.appid,
        "filter": FILTER_RECENT,
        "languages": game.languages or ["all"],
        "cursor": cursor,
        "num_per_page": 100,
        "filter_offtopic_activity": False,   # 리뷰 폭탄으로 분류된 것도 포함
    }
    if game.purchase_type_int is not None:
        p["purchase_type"] = game.purchase_type_int
    if date_range:
        p["date_range_start"], p["date_range_end"] = date_range
    key = os.environ.get("STEAM_API_KEY")
    if key:
        p["key"] = key
    return p


def _fetch(session, game, cursor, date_range):
    payload = _payload(game, cursor, date_range)
    params = {"input_json": json.dumps(payload)}
    if "key" in payload:
        params["key"] = payload["key"]
    r = session.get(ENDPOINT, params=params, timeout=TIMEOUT)
    if r.status_code != 200:
        raise requests.HTTPError(f"HTTP {r.status_code}: {r.text[:300]}", response=r)
    data = r.json()
    return data.get("response", data)


def _run_window(session, game, out, state_path, seen, date_range, max_n, label):
    tag = f"[{game.slug}{label}]"
    state = _load_state(state_path)
    if state["done"]:
        logging.info(f"{tag} 이미 완료됨. 건너뜀.")
        return

    fails, backoff, empty = 0, BACKOFF_START, 0
    while True:
        try:
            data = _fetch(session, game, state["cursor"], date_range)
        except (requests.RequestException, ValueError) as e:
            fails += 1
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status == 400:
                logging.error(f"{tag} 요청 형식 오류(400): {e}")
                return
            if fails >= MAX_CONSECUTIVE_FAILS:
                logging.error(f"{tag} 연속 실패 {fails}회. 다음 실행 때 이어받습니다.")
                raise Stop()
            wait = min(backoff, BACKOFF_MAX) + random.uniform(0, 10)
            logging.warning(f"{tag} 실패({fails}) {e} — {wait:.0f}초 대기")
            time.sleep(wait)
            backoff *= 2
            continue
        fails, backoff = 0, BACKOFF_START

        if state.get("query_summary") is None and data.get("query_summary"):
            state["query_summary"] = data["query_summary"]
            qs = data["query_summary"]
            logging.info(f"{tag} 요약: total_reviews={qs.get('total_reviews')} "
                         f"total_matching={data.get('total_matching')} score={qs.get('review_score_desc')}")
            if not qs.get("total_reviews"):
                logging.warning(f"{tag} 리뷰 0건. 무료 게임이면 purchase_type: all 로 설정했는지 확인하세요.")

        reviews = data.get("reviews") or []
        new = 0
        for rv in reviews:
            rid = rv.get("recommendationid")
            if rid in seen:
                continue
            seen.add(rid)
            out.write(json.dumps(rv, ensure_ascii=False) + "\n")
            new += 1
        out.flush()
        state["collected"] = state.get("collected", 0) + new

        nxt = data.get("cursor")
        finished = (not reviews) or (not nxt) or (nxt == state["cursor"])
        empty = empty + 1 if new == 0 else 0
        if nxt:
            state["cursor"] = nxt
        if finished or empty >= 5:
            state["done"] = True
            _save_state(state_path, state)
            logging.info(f"{tag} 완료 — 이번 구간 {state['collected']}건 (누적 {len(seen)}건)")
            return
        if max_n and len(seen) >= max_n:
            _save_state(state_path, state)   # done=False: max를 늘리면 이어받기 가능
            logging.info(f"{tag} 최대 건수 도달 — 누적 {len(seen)}건에서 중단")
            raise Stop()

        _save_state(state_path, state)
        if len(seen) % 1000 < 100:
            logging.info(f"{tag} 진행 누적 {len(seen)}건")
        time.sleep(BASE_DELAY + random.uniform(0, JITTER))


def _sample_days(game):
    d = datetime.strptime(game.sample_from, "%Y-%m-%d")
    end = datetime.strptime(game.sample_to, "%Y-%m-%d")
    out = []
    while d <= end:
        out.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=game.sample_every_days)
    return out


def collect_game(project, game, max_override=None):
    raw = project.raw_path(game)
    state_path = project.raw_dir / f"{game.stem}.state.json"
    seen = {r.get("recommendationid") for r in iter_reviews(raw)}
    max_n = max_override or game.max
    logging.info(f"[{game.slug}] 시작 — 기존 {len(seen)}건, 언어={game.languages or 'all'}, "
                 f"구매유형={game.purchase_type or 'API 기본(steam)'}, 최대={max_n or '제한 없음'}")
    if max_n and len(seen) >= max_n:
        logging.info(f"[{game.slug}] 이미 최대 건수 도달. 건너뜀.")
        return
    session = requests.Session()
    session.headers["User-Agent"] = "steam-review-lab/1.0 (research)"
    try:
        with raw.open("a", encoding="utf-8") as out:
            if game.sample_every_days:
                days = _sample_days(game)
                logging.info(f"[{game.slug}] 표본 날짜 {len(days)}개 ({game.sample_every_days}일 간격)")
                for day in days:
                    ws = project.raw_dir / f"{game.stem}.{day}.state.json"
                    _run_window(session, game, out, ws, seen, (to_ts(day), to_ts(day, True)), max_n, f" {day}")
            else:
                dr = (to_ts(game.date_from), to_ts(game.date_to, True)) if game.date_from and game.date_to else None
                _run_window(session, game, out, state_path, seen, dr, max_n, "")
    except Stop:
        pass
    logging.info(f"[{game.slug}] 종료 — 누적 {len(seen)}건")


def run(project, only=None, max_override=None):
    _setup_logging(project)
    for g in project.games:
        if only and g.slug not in only:
            continue
        collect_game(project, g, max_override)
    logging.info("수집 종료.")
