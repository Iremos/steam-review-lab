"""사용법: python -m srl <단계> -c configs/<프로젝트>.yaml

단계
  collect   스팀 리뷰 수집 (--only slug1,slug2 / --max N)
  profile   언어·월·플레이타임·결정 구간별 긍정률과 잔존 대리 지표
  cross     같은 유저의 게임 간 이동·평가 변화·복귀
  sample    AI 태깅용 층화 표본 + 작업 파일 분할
  prompt    태깅 작업 지침(AGENT_INSTRUCTIONS.md) 생성
  tag       태그 병합 + 블라인드 검증 + 그룹별 카테고리 비율
  events    운영 결정 전후 비교
"""

import argparse
import sys

from . import collect, config, cross, events, profile, sample, tagging


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # 윈도우 터미널 한글 깨짐 방지
    ap = argparse.ArgumentParser(prog="python -m srl", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=["collect", "profile", "cross", "sample", "prompt", "tag", "events"])
    ap.add_argument("-c", "--config", required=True, help="configs/<프로젝트>.yaml")
    ap.add_argument("--only", help="collect: 쉼표로 구분한 slug만")
    ap.add_argument("--max", type=int, help="collect: 게임당 최대 건수")
    a = ap.parse_args(argv)
    p = config.load(a.config)
    print(f"== {p.title} / {a.stage}")
    if a.stage == "collect":
        collect.run(p, only=a.only.split(",") if a.only else None, max_override=a.max)
    elif a.stage == "profile":
        profile.run(p)
    elif a.stage == "cross":
        cross.run(p)
    elif a.stage == "sample":
        sample.run(p)
    elif a.stage == "prompt":
        tagging.prompt(p)
    elif a.stage == "tag":
        tagging.run(p)
    elif a.stage == "events":
        events.run(p)


if __name__ == "__main__":
    main()
