# 킹스로드 라이브 운영 결정 평가 (진행 중)

> 설정: `configs/kingsroad_liveops.yaml` · 코드북: `codebooks/kingsroad_v1.md`

## 질문

1. 서구 출시 → 아시아 재설계 → 글로벌 통합으로 이어진 운영 결정은 유저에게 어떤 반응을 남겼나? 언어권마다 달랐나?
2. 같은 "싱글 RPG + 라이브 서비스" 구조에서 외형 과금 모델(연운)과 무엇이 달랐나?
3. IP 팬덤이 원한 게임과 실제 게임은 어디서 어긋났나?
4. 남은 불만을 기준으로, 다음 운영 결정은 무엇이어야 하나? (개선안 + KPI)

## 대상

| slug | 앱 | 비고 |
|---|---|---|
| kingsroad_2025 | 3183280 | 서구판. 2025-03 유료 얼리 액세스 → 2025-05 무료 출시. 현재 판매 종료 |
| kingsroad_2026 | 4214820 | 2026-05 아시아 출시와 함께 새 앱으로 출시. 2026-10 글로벌 통합 |
| wwm_en_ko | 3564740 | 비교군 연운 (영어·한국어만). 같은 구조, 외형 중심 과금 |

무료 게임이라 모두 `purchase_type: all`로 수집 (기본값이면 0건).

## 운영 결정 타임라인과 출처

| 날짜 | 결정 | 출처 |
|---|---|---|
| 2025-03-26 | 스팀 유료 얼리 액세스, 파운더스 팩 25~90달러 | [TweakTown](https://www.tweaktown.com/news/104124/game-of-thrones-kingsroad-online-co-op-action-rpg-coming-to-steam-early-access-for-25/index.html) |
| 2025-05-21 | 서구 무료 정식 출시 (PC·모바일) | [Game Developer](https://www.gamedeveloper.com/press-release/game-of-thrones-kingsroad-launches-today-available-on-ios-android-steam-and-epic-games-store) |
| 2026-04-17 | 아시아 출시 전 스팀 플레이테스트 (~04-24) | [Korea Herald](https://www.koreaherald.com/article/10700460) |
| 2026-05-14 | 아시아판 PC 선출시. 유료 장비 가챠 제거, 월정액·배틀패스·외형 중심, 유료 순간이동 무료화, 거래소 | [PR Newswire](https://www.aap.com.au/aapreleases/cision20260514ae59551/), [다음 뉴스](https://v.daum.net/v/VOV8MnTsTC), [CEO스코어데일리](https://www.ceoscoredaily.com/page/view/2026050610280322809) |
| 2026-05-21 | 모바일 출시 | [게임메카](https://www.gamemeca.com/en/view.php?gid=1775480) |
| 2026-05-28 | 첫 개발자 라이브: "이중 과금" 지적받은 경험치 팩 무료 전환 | [CEO스코어데일리](https://ceoscoredaily.com/page/view/2026052915004099780) |
| 2026-06-10 | 첫 대규모 업데이트 | 같은 기사 |
| 2026-10-13 | 글로벌 콘텐츠 통합 서버: 성장 재설계, 전투 개편, 협동 조기 개방, 멤버십·배틀패스 중심 | [Gamespress](https://www.gamespress.com/GAME-OF-THRONES-KINGSROAD-ANNOUNCES-GLOBAL-CONTENT-ALIGNMENT) |
| 2025-11-14 | (비교군) 연운 글로벌 출시 | [Wccftech](https://wccftech.com/review/where-winds-meet/) |

## 외부 지표 (리뷰 밖)

- 모바일 매출: 2025-05 글로벌 출시 후 36일간 약 110만 달러 (AppMagic 추정, [PocketGamer.biz](https://www.pocketgamer.biz/game-of-thrones-kingsroad-surpasses-1m-on-mobile-after-36-days))
- 스팀 동시접속: SteamDB에서 별도 수집 예정

## 진행 상황

- [x] 수집 (2026-12-15): kingsroad_2025 8,144건 / kingsroad_2026 4,336건, 연운 진행 중
- [ ] 프로파일·교차 리뷰어·결정 전후 비교
- [ ] 코드북 파일럿 200건 → 사람 전수 검토 → 다른 AI로 교차 채점 → v2
- [ ] 본 태깅 + 블라인드 검증
- [ ] 직접 플레이 로그 (첫 30분, 첫 과금 노출, 첫 성장 벽, 클래스·전투)
- [ ] 개선안 3개 + KPI, 일일 리뷰 모니터링
