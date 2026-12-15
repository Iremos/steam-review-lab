"""프로젝트 설정(YAML) 읽기와 경로 규칙.

경로 규칙 (프로젝트 이름이 p일 때)
  data/p/raw/        수집 원본 <appid>_<slug>.jsonl   ← 커밋 금지 (SteamID 포함)
  data/p/work/       표본·태깅 작업 파일 (리뷰 원문 포함) ← 커밋 금지
  projects/p/results/  집계 결과 CSV (원문·ID 없음)  ← 커밋 가능
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))

PURCHASE_TYPES = {"steam": 0, "all": 1, "non_steam": 2}


@dataclass
class Game:
    appid: int
    slug: str
    name: str = ""
    role: str = "target"                 # target / comparison
    purchase_type: object = None         # "steam" | "all" | "non_steam" | int | None(API 기본=steam)
    languages: list = None               # None = 전 언어
    date_from: str = None                # "YYYY-MM-DD" (한국 시간)
    date_to: str = None
    sample_every_days: int = None        # N일마다 하루치 전부 (체계적 표본)
    sample_from: str = None
    sample_to: str = None
    max: int = None

    @property
    def stem(self):
        return f"{self.appid}_{self.slug}"

    @property
    def purchase_type_int(self):
        if self.purchase_type is None:
            return None
        if isinstance(self.purchase_type, int):
            return self.purchase_type
        return PURCHASE_TYPES[self.purchase_type]


@dataclass
class Project:
    name: str
    title: str
    games: list
    decisions: list = field(default_factory=list)
    pairs: list = field(default_factory=list)
    profile: dict = field(default_factory=dict)
    sampling: dict = field(default_factory=dict)
    tagging: dict = field(default_factory=dict)
    events: dict = field(default_factory=dict)
    raw_dir: Path = None
    work_dir: Path = None
    results_dir: Path = None

    def game(self, slug):
        for g in self.games:
            if g.slug == slug:
                return g
        raise KeyError(slug)

    def raw_path(self, game):
        return self.raw_dir / f"{game.stem}.jsonl"


def load(path):
    path = Path(path)
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    name = cfg["project"]
    games = [Game(**g) for g in cfg["games"]]
    p = Project(
        name=name,
        title=cfg.get("title", name),
        games=games,
        decisions=cfg.get("decisions", []) or [],
        pairs=cfg.get("pairs", []) or [],
        profile=cfg.get("profile", {}) or {},
        sampling=cfg.get("sampling", {}) or {},
        tagging=cfg.get("tagging", {}) or {},
        events=cfg.get("events", {}) or {},
    )
    paths = cfg.get("paths", {}) or {}
    p.raw_dir = _resolve(paths.get("raw", f"data/{name}/raw"))
    p.work_dir = _resolve(paths.get("work", f"data/{name}/work"))
    p.results_dir = _resolve(paths.get("results", f"projects/{name}/results"))
    for d in (p.raw_dir, p.work_dir, p.results_dir):
        d.mkdir(parents=True, exist_ok=True)
    return p


def _resolve(s):
    q = Path(s)
    return q if q.is_absolute() else ROOT / q


def to_ts(day, end=False):
    """'YYYY-MM-DD'(한국 시간) → Unix timestamp. end=True면 그날 23:59:59."""
    d = datetime.strptime(str(day), "%Y-%m-%d").replace(tzinfo=KST)
    if end:
        d += timedelta(days=1, seconds=-1)
    return int(d.timestamp())


def ts_day(ts):
    return datetime.fromtimestamp(ts, KST).strftime("%Y-%m-%d")


def ts_month(ts):
    return datetime.fromtimestamp(ts, KST).strftime("%Y-%m")
