# 원 분석 결과 (2026-11, 고정본)

`findings.md`의 수치가 나온 집계 파일이다. 리팩토링 이전 스크립트로 만들었기 때문에,
지금 `python -m srl ...`로 다시 돌리면 `../results/`에 열 구성이 조금 다른 새 파일이 생긴다.
(예: 교차 리뷰어의 '이동' 평가 조합은 원본이 겹치는 리뷰어 전체 기준, 새 코드는 이동한 유저 기준)

| 파일 | 내용 |
|---|---|
| profile_by_lang / month / playtime.csv | 게임 × 언어·월·플레이타임 구간별 건수, 긍정률 |
| cross_overlap_counts / share.csv | 게임 간 겹치는 리뷰어 수와 비율 |
| cross_pairs_detail.csv | 관심 쌍별 이동 방향, 평가 조합, 이탈 지표 |
| group_category_rates.csv, 태깅결과_그룹별_카테고리비율.csv | 표본 그룹 × 카테고리 칭찬·불만 비율 (2,806건) |
| matrix.json | 기회 매트릭스 좌표 [카테고리, 원조 불만율, 영웅입지전 불만율(가중)] |
