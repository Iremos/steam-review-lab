# steam-review-lab

스팀 리뷰로 게임의 사업 결정을 평가하는 분석 루프. 리뷰 수집, 언어·시기·플레이타임별 프로파일, 동일 유저 교차 추적,
LLM 태깅과 블라인드 검증, 결정 전후 비교를 설정 파일 하나로 실행하고, 단계마다 사람이 검토하는 관문을 둬 결론의 신뢰도를 지킨다.

> 한 줄로: **"그 결정이 유저에게 어떤 반응을 남겼나"를 측정하는 재사용 가능한 분석 루프**

## 분석 루프

```
① 질문 정의 ──→ ② 수집 ──→ ③ 프로파일 ──→ ④ 가설
                                              │
⑧ 다음 질문 ←── ⑦ 결론·제안 ←── ⑥ 검증 ←── ⑤ AI 태깅
```

| 단계 | 명령 | 사람이 확인하는 관문 |
|---|---|---|
| ② 수집 | `collect` | 스토어 표시 건수와 수집 건수가 맞나 (무료 게임 0건 문제 등) |
| ③ 프로파일 | `profile` `cross` `events` | |
| ⑤ 표본·지침 | `sample` `prompt` | 파일럿 태그 전수 검토 → 코드북 경계 규칙 보완 |
| ⑥ 검증·집계 | `tag` | 다른 작업자(다른 AI)의 블라인드 재태깅으로 F1 측정, 약한 카테고리 표시 |
| ⑦ 결론 | | 가장 그럴듯한 해석일수록 기록으로 반론 검증 |

전체 절차는 [`skills/steam-review-analysis/SKILL.md`](skills/steam-review-analysis/SKILL.md)에 있다 (Claude 스킬 형식).

## 프로젝트

| 프로젝트 | 질문 | 규모 | 상태 |
|---|---|---|---|
| [역사 전략 게임 시장의 빈자리](projects/strategy_rtk_civ/findings.md) | 대형 시리즈가 버티는 역사 전략 PC 시장에 신작이 들어갈 자리가 있나? | 6개 게임, 리뷰 420,657건, 태깅 2,806건 (micro-F1 0.82) | 완료 |
| [킹스로드 라이브 운영 결정 평가](projects/kingsroad_liveops/README.md) | 서구 출시 → 아시아 재설계 → 글로벌 통합은 어떤 반응을 남겼나? | 2개 앱 + 비교군 | 진행 중 |

**역사 전략 분석의 주요 발견**
- 삼국지8 리메이크에서 신규 진입작(영웅입지전)으로 넘어간 유저의 49%가 부정→긍정으로 평가를 바꿨고, 반대는 2.8%
- 문명7은 10시간 미만 플레이어 긍정률 37% (전작 80%) — 초반 이탈이 핵심
- "흥행은 민족주의 덕분"이라는 반론: 게임성 언급 없이 민족 감정만 드러낸 중국어 리뷰는 2.5%
- 신규 진입작의 긍정 리뷰 안에도 전략 깊이 불만 20% → 아무도 채우지 못한 자리

## 시작하기

```bash
pip install -r requirements.txt

# 1) 설정 파일 작성: configs/<프로젝트>.yaml (기존 설정 두 개를 복사해서 시작)
# 2) 단계별 실행
python -m srl collect -c configs/kingsroad_liveops.yaml               # 전체
python -m srl collect -c configs/kingsroad_liveops.yaml --only wwm_en_ko --max 20000
python -m srl profile -c configs/kingsroad_liveops.yaml
python -m srl cross   -c configs/kingsroad_liveops.yaml
python -m srl events  -c configs/kingsroad_liveops.yaml
python -m srl sample  -c configs/kingsroad_liveops.yaml
python -m srl prompt  -c configs/kingsroad_liveops.yaml               # 태깅 작업 지침 생성
#    → 작업자(LLM)가 data/<프로젝트>/work/tagging/chunks/*.txt 를 태깅해 out/ 에 저장
python -m srl tag     -c configs/kingsroad_liveops.yaml               # 병합 + 블라인드 검증 + 집계
```

윈도우 Git Bash에서 한글이 깨지면 실행 전에 `chcp.com 65001`.

### 설정 파일에서 정하는 것

| 키 | 내용 |
|---|---|
| `games` | 앱 ID, slug, 역할(target/comparison), `purchase_type`(무료 게임은 `all`), `languages`, 기간(`date_from`/`date_to`), 체계적 표본(`sample_every_days`) |
| `decisions` | 운영 결정 타임라인 (날짜, 이름, 해당 게임). 프로파일 구간과 전후 비교의 기준 |
| `pairs` | 교차 리뷰어를 볼 게임 쌍 (A → B) |
| `sampling.groups` | 태깅 표본 그룹 (게임, 추천 여부, 기간, 건수, 이동 유저) |
| `tagging` | 코드북 경로, 카테고리 코드, 플래그, 예시 |
| `paths.raw` | 원본 위치 (기본 `data/<프로젝트>/raw`, 다른 폴더를 그대로 가리켜도 된다) |

## 폴더 구조

```
srl/                  분석 도구 (collect · profile · cross · sample · tagging · events)
configs/              프로젝트별 설정
codebooks/            태깅 카테고리 사전 (경계 규칙 포함, 버전 관리)
prompts/              태깅 작업 지침 템플릿
skills/               분석 루프 절차 (Claude 스킬)
projects/<프로젝트>/   질문·출처·발견 정리, results/ 집계 결과 (원문·ID 없음)
data/                 리뷰 원본·작업 파일 — 커밋 금지 (.gitignore)
```

## 데이터 원칙

- 스팀 공식 API(`IUserReviewsService/GetAppReviews`)만 사용. 호출 한도는 기다려서 지키고 우회하지 않는다.
- 리뷰 원본에는 작성자 SteamID와 원문이 있다. `data/` 밖으로 내보내지 않고, 매칭에만 쓰며 결과에는 해시만 남긴다.
- 저장소에는 코드, 설정, 코드북, 집계 결과만 올린다.

## 한계

- 스팀만 본다 (모바일·콘솔·다른 스토어 제외). 리뷰를 쓴 사람만 본다 (조용한 다수는 보이지 않는다).
- 리뷰 수는 판매량이 아니다. 교차 리뷰어는 열성 유저라 하한값이다.
- 결정 전후 비교는 인과가 아니다. 같은 시기에 겹친 결정과 외부 사건은 분리되지 않는다.

---

작성: 김재원 ([@Iremos](https://github.com/Iremos))
