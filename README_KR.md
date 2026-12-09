# 남부 제조업의 노동시장 여건과 NLRB 대표선출 청원
## 조지아·앨라배마·사우스캐롤라이나·노스캐롤라이나·테네시, 2015–2025, 카운티 × 산업군 × 분기 사전명세 패널

> 검토용 한국어판입니다. 공개 최종본은 영문 `README.md`이며, 두 문서의 내용은 같습니다.

<p align="center">
  <strong>자동차·항공우주와 인접 제조업에서 지역 고용과 임금이 변하면, 다음 분기에 NLRB 대표선출 청원(RC)이 뒤따르는가?</strong><br>
  <em>NLRB 사건 기록 · BLS QCEW · BLS CPI-U · Census 지리 · OSHA ITA · 고정효과 Poisson PML · 사전명세 · 공개 자료만으로 전 과정 스크립트화</em>
</p>

> **현재 상태 (2026년 12월).** 프로토콜(v2.3)을 2026-12-08에 기술통계 모드로 동결했습니다(`outputs/freeze_record.md`).
> 확증 모형에 필요한 만큼 청원 사건이 패널에 들어오지 않아 사전에 정한 대체 경로를 따랐고, 4절은 추정치나 검정 없이
> 건수와 비율만 보고합니다. 동결 이후의 변경은 `outputs/deviation_log.md`에 적습니다.

---

## 1. 동기

**실무 측면.** 2024년 남부 자동차 산업의 대표선출 선거는 전국적 주목을 받았습니다. 4월 테네시주 채터누가의 폭스바겐
공장 노동자들은 NLRB 선거에서 2,628 대 985로 UAW 대표를 선택했고, 이는 2014년과 2019년 근소한 차이의 패배 이후 세 번째
시도였습니다([CBS News/AP](https://www.cbsnews.com/news/vw-volkswagen-uaw)). 4주 뒤 앨라배마주 밴스 일대의
메르세데스-벤츠 공장 노동자들은 2,642 대 2,045로 대표 선출을 거부했습니다([PBS NewsHour/AP](https://www.pbs.org/newshour/amp/politics/employees-at-alabama-mercedes-plants-vote-56-percent-against-union-slowing-uaw-effort-in-south)).
그보다 앞선 2023년 8월, NLRB는 *Cemex Construction Materials Pacific*, 372 NLRB No. 130에서 승인(recognition)과
구제적 교섭명령의 법리를 바꾸었습니다([ABA 요약](https://www.americanbar.org/groups/labor_law/publications/labor_employment_law_news/fall-issue-2023/the-nlrb-cemex-decision-and-its-implications/)).
개별 선거는 사례 연구일 뿐입니다. 노사 양측의 실무자, 행정기관, 연구자에게 필요한 것은 집계 수준의 그림입니다. 수백 개
카운티와 여러 산업에 걸쳐, 청원 접수는 지역 노동시장과 함께 어떻게 움직이는가?

**이론 측면.** 노조 성장의 고전적 모형은 조직화를 고용 증가, 물가 상승, 실업, 기존 조직률과 연결합니다
([Ashenfelter & Pencavel, 1969](https://doi.org/10.2307/1880530)). Hirschman의 이탈–발언(exit–voice) 틀
([1970](https://www.hup.harvard.edu/books/9780674276604))은 외부 선택지가 좁아지면 불만을 가진 근로자가 이탈 대신
발언으로 돌아선다고 예측합니다. 두 갈래는 지역 고용 증가에 대해 서로 다른 방향(교섭력 강화 대 외부 선택지 개선)을
가리키므로, 모든 검정은 양측검정입니다. NLRA 8(a)(1)·8(a)(3) 위반 혐의는 근로자의 조직 활동 권리에 대한 사용자 행위를
다루며([29 U.S.C. § 158](https://www.law.cornell.edu/uscode/text/29/158)), 청원과의 시간적 선후는 셀 단위의 순서를
기술합니다.

**이 설계를 택한 이유.** 전국 시계열은 지역 여건을 평균으로 지워버립니다. QCEW는 카운티 × NAICS 4자리 단위로 고용·임금·
사업장 수를 매 분기 공표하고, NLRB 기록은 청원마다 위치와 날짜를 줍니다. 둘을 카운티 × 산업 × 분기로, 시차와 사전명세
규칙을 두고 연결하는 것이 이 프로젝트의 기여입니다. 이전 저장소 [NLRB-EXIT-VOICE-GEO](https://github.com/yechansota/NLRB-EXIT-VOICE-GEO)의
이탈–발언 분석을 더 세밀한 지리·산업 단위로 잇습니다.

**연구의 독립성.** 저자는 연구 대상 지역의 한 제조업체에서 인사 업무를 맡고 있습니다. 이 연구는 공개 자료만 쓰고,
어떤 사용자와도 무관하게 수행되었으며, 산출물이 개별 사업장 평가에 쓰일 수 없도록 설계했습니다. 공개 산출물은
카운티 × 산업군 × 분기 셀 또는 그보다 큰 단위로만 집계되고, 사건 단위 코딩 파일은 기본 설정상 버전 관리에서
제외됩니다. 금지 용도는 [`docs/PROTOCOL.md`](docs/PROTOCOL.md) 9절에 있습니다.

## 2. 연구 질문과 가설

> 한 제조업 산업군에서 카운티 수준의 직전 고용 증가율, 임금 증가율, 선행 부당노동행위(ULP) 혐의 건수는 다음 분기 같은
> 카운티·산업군에서 접수되는 RC 청원 수와 관련되는가?

| ID | 설명변수 ($t-1$ 시점 또는 $t-4\dots t-1$ 기간) | 구분 |
|---|---|---|
| H1 | 고용 증가율(전년 동기 대비, 로그) | 확증 |
| H2 | 평균 주급 증가율(전년 동기 대비, 로그) | 확증 |
| H3 | 선행 8(a)(1)/(3) 혐의(8(a)(5) 없음), 4분기 | 확증 |
| H2a / H2b | 실질임금 하락 지시변수 / 4분기 중 하락 횟수 | 보조 |
| H4 | H3 기울기의 산업군 간 차이(Wald) | 보조 |

확증 가설군은 α = 0.05에서 Holm 보정합니다. 전체 프로토콜: [`docs/PROTOCOL.md`](docs/PROTOCOL.md).

## 3. 설계 요약

| | |
|---|---|
| 단위 | 카운티 × 산업군 × 분기; 결과 기간 2015Q1–2025Q4, 이력은 2013Q1부터 |
| 산업 | 핵심 3361, 3362, 3363, 3364; 인접 333, 3359(배터리 포함), 335R = 335 − 3359 |
| 결과변수 | 사용자 NAICS와 사업장 카운티가 모두 High 또는 Medium으로 코딩된 RC 청원 수 |
| 노출 | 오프셋 $\ln N_{cg,t-1}$ (QCEW 사업장 수, 항상 공표됨) |
| 주 모형 | PPML, 주 + 산업군 + 연-분기 고정효과, 카운티 군집 표준오차 |
| 강건성 | 더미 NB2, 카운티 FE, cloglog, 허들, 대체 결과변수 6종, 신뢰 등급, 주, 기간, 결측 처리 전략(약 50개 명세) |
| 검증 | 시점 외 검증(학습 2015–2021, 검증 2022–2023, 홀드아웃 2024–2025), 예측 가능한 FE 구성. 보조로 롤링 오리진 점검(시험 연도 2018–2023, 홀드아웃 미사용) |

$$\mathbb E[Y_{cgt}]=\exp\big(\ln N_{cg,t-1}+\beta_1 g^{E}_{cg,t-1}+\beta_2 g^{W}_{cg,t-1}+\beta_3\mathrm{CA}^{a13}_{cg,[t-4,t-1]}+\beta_4\mathrm{CA}^{a5}_{cg,[t-4,t-1]}+\beta_5\mathrm{RC}_{cg,[t-4,t-1]}+\alpha_s+\gamma_g+\delta_t\big)$$

**원래 계획에 대한 수정 한 가지 (원본 vs 검증본).** 연-분기 고정효과와 단일 전국 디플레이터를 쓰면 로그 실질임금
증가율과 로그 명목임금 증가율은 같은 계수를 줍니다. $\beta(g^W_{cgt}-\pi_t)+\delta_t=\beta g^W_{cgt}+(\delta_t-\beta\pi_t)$
이기 때문입니다. 따라서 실질임금의 내용은 실질 하락 지시변수와 지역(division) CPI로 검정하고, 파이프라인이 이 항등식을
수치로 확인합니다.

**사전명세 작업 흐름.**
`data` → `build` → NAICS 수작업 검토 → `feasibility`(중단 규칙과 정밀도 시뮬레이션; 설명변수–결과 추정 없음) →
**동결**(프로토콜, 키워드 사전, 수작업 코딩, 모든 원자료의 SHA-256) → `models` → 검증 → 그림 → 감사. 이후 변경은 재실행 전에
`outputs/deviation_log.md`에 기록합니다. 동결 전에 자료를 본 내역은 [`docs/DATA_ACCESS_LOG.md`](docs/DATA_ACCESS_LOG.md)에
모두 적습니다.

## 4. 결과

사전등록은 2026-12-08(03:51 UTC)에 기술통계 모드로 동결했습니다. 기간 내 RC 사건을 모두 검토한 상태에서 Plan A 패널에
들어간 사건은 40건으로 중단 규칙 기준 50건에 못 미치며, 패널 밖 대상 사건을 모두 되살려도 최대 47건입니다. 따라서
코딩으로만 고칠 수 있는 중단 규칙이 실패해 프로토콜의 대체 경로를 따랐고, `outputs/descriptive/`에 설명변수 구간별
건수·노출·비율을 담았습니다. 모형, 검정, p값, 구간은 계산하지 않았고, H1–H3은 추정하지 않았으며, H4는 추정 불가로
보고합니다. 구간 사이의 차이는 효과의 증거가 아닙니다.

**사건.** 2015–2025년 대상 산업군의 RC 청원 40건이 패널에 들어갔습니다(경계 사례를 빼면 25건). 카운티 또는 주 × 산업군 ×
분기 셀 53,755개, 사업장-분기 약 235,000개 기준으로 사업장-분기 1,000개당 청원 0.17건입니다(경계 사례 제외 시 0.11건).
산업군별: 기계(333) 10건, 자동차 부품(3363) 10건, 항공우주(3364) 9건, 자동차(3361) 7건, 전기장비(3359 제외, 335R) 3건,
기타 전기장비·배터리(3359) 1건, 차체·트레일러(3362) 0건. 주별: 테네시 16건, 앨라배마 11건, 노스캐롤라이나 7건,
사우스캐롤라이나 5건, 조지아 1건. 2023년 3분기 이후에는 RC 8건과 RM 1건이 있습니다(RC + RM 9건).

![설명변수 구간별 청원 비율: 고용 증가율, 임금 증가율, 이전 혐의](figures/fig10_descriptive_rates.png)

**구간 비교를 읽는 법.** 기술통계 표와 그림 10의 모든 비교에는 다음 세 가지 제약이 따릅니다.

1. *비공개 설명변수.* 40건 중 24건이 t−1 시점에 QCEW가 고용이나 임금을 공개하지 않은 셀에서 나왔으므로, 고용·임금
   증가율 5분위는 16건에 기댑니다. 비공개 셀의 비율(1,000개당 0.25건)은 관측된 어느 5분위보다 높습니다. 비공개 셀은
   무작위가 아니며(사업장이 적고 한 사용자가 지배하는 경우가 많음), 관측된 5분위는 비공개 셀도 패널 전체도 대표하지
   않습니다.
2. *적은 건수.* 관측된 5분위와, 이전 혐의나 청원이 1건 이상인 구간에는 사건이 각각 0~6건뿐입니다. 직전 4개 분기에
   8(a)(1)/(3) 혐의가 1건 이상 있던 셀의 비율(1,000개당 1.18건, 1.32건)은 혐의가 없던 셀(0.15건)보다 높지만 사건 5건에서
   나온 값이며, 혐의와 청원은 같은 조직 활동을 함께 반영할 수 있습니다(6절). 고용 증가율 5분위의 사건은 1, 5, 6, 3,
   1건입니다.
3. *경계 사례와 코더 1인.* 40건 중 15건이 경계 사례이며, 이를 빼면 25건이 남습니다. 모든 코드가 코더 한 명에게서
   나왔으므로(6절) 건수는 이 분류 판단에 기댑니다.

동결 전 파이프라인은 그림 3개(연도별 청원, 사건 배정 경로, 산업군별 QCEW 비공개 비율)를 `figures/`에 썼고, 기술통계
모드에서 구간별 기술 비율(그림 10)을 하나 더 씁니다. 모두 라이트·다크 두 버전과 `outputs/figures_data/`의 CSV 쌍둥이
파일이 있습니다. 모형 경로의 그림(가설 추정치, 민감도 포레스트, 루토그램, 홀드아웃 보정, 예측 비교)은 만들지 않았습니다.

### 동결 후 탐색 추가분 (변경 기록 DL-3~DL-5)

아래 산출물은 동결 뒤에 추가한 탐색 결과입니다. 집계만 담았고 검정이나 모형은 없습니다. 하나라도 그리기 전에 두
가지 규칙을 정했습니다. 2024~2025년에 접수된 전 산업 RC 청원과 모든 NLRB 선거 결과는 후속 연구(프로토콜 v3)를
위해 봉인합니다. 사용자 이름은 청원 단위가 1,000명 이상인 사업장에만 쓰고, 나머지 사업장은 1절에서 밝힌 목적에
맞게 익명으로 둡니다.

**지도.** 대상 산업 청원 47건(패널 40건)은 25개 카운티에 있고, Hamilton TN(6건), Guilford NC(4건), Maury TN(4건)이
그중 14건을 차지합니다(그림 11a). 전 산업에서는 2015~2023년에 RC 청원 594건이 접수됐습니다. 519건은 467개 카운티
중 141곳에 배정됐고 75건은 카운티를 알 수 없으며, 상위 10개 카운티가 배정된 청원의 37%를 차지합니다(그림 11b).
제조업 조직화와 전체 조직화는 다른 곳에서 일어났습니다. 전 산업 청원이 가장 많은 5개 카운티(Fulton GA 40,
Shelby TN 29, Mecklenburg NC 21, DeKalb GA 17, Jefferson AL 16)의 2015~2023년 대상 산업 청원은 3건뿐이고, 대상
산업 청원이 2건 이상인 10개 카운티 중 두 곳(Maury TN, Peach GA)에는 다른 산업 청원이 없었습니다
(`outputs/exploratory/t2_county_contrast.csv`). 건수는 지역 경제 규모로 보정하지 않았습니다.

![카운티별 대상 산업 RC 청원, 2015–2025](figures/fig11a_target_rc_map.png)

![카운티별 전 산업 RC 청원, 2015–2023](figures/fig11b_all_rc_2015_2023_map.png)

**캠페인 특징**(`outputs/exploratory/campaign_tables.md`). 47건은 33개 사업장에서 나왔고, 청원서에 적힌 근로자는
28,069명입니다(단위 중앙값 146명). 1,000명 이상을 적은 청원 9건(5개 사업장)이 근로자의 82%를 차지하고, 32건은
200명 미만입니다. 청원을 가장 많이 낸 노조는 기계·항공노조(IAM, 13건, 항공 12건 중 9건)이고, UAW의 12건이
근로자의 51%를 차지합니다. 건설·배관 계열 노조(배관공, 목수, 보일러공)가 8건을 냈는데, 7건이 기계 산업이고 7건이
2020년 이후입니다. 15건(32%)은 다른 캠페인에서 청원이 있었던 사업장의 반복 청원이고, 청원이 2건 이상인 9개
사업장이 47건 중 23건을 차지합니다. 그림 12는 사업장마다 한 줄로 보여 줍니다.

![사업장별 대상 산업 RC 청원, 2015–2025](figures/fig12_target_rc_sites_timeline.png)

사업장은 같은 주·도시에서 employer_key나 사용자 이름의 첫 고유 단어가 같은 청원을 묶은 것입니다. 한 곳은 손으로
합쳤고(같은 도시의 사용자 이름 표기 차이), 합침 목록은 저장소 밖에 두며 요청하면 제공합니다(DL-5). 같은 카운티·
같은 산업군이라도 사용자나 주소가 다른 사업장은 따로 두었습니다.

**사례 비교: 청원 단위가 1,000명 이상인 5개 사업장.** 결과는 언론 보도에서만 가져왔고 NLRB 결과는 보지
않았습니다.

| 사업장 | 청원 수, 2015–2025 | 이전 시도 | 단위를 좁힌 청원 | 본사 | 청원 노조 | 사용자 태도(보도) | 결과(보도) |
|---|---|---|---|---|---|---|---|
| Volkswagen, 채터누가 TN | 4 | 2014년 전체 투표 패배, 712 대 626 [1] | 2015년, 숙련공 164명 | 독일 | UAW | 중립(분석가 평가) [5] | 2015 승 108 대 44 [2]; 2019 패 776 대 833 [3]; 2024 승 2,628 대 985 [4] |
| Boeing, 노스찰스턴 SC | 3 | 2015년 청원, 투표 전 철회 [6] | 2018년, 비행라인 기술자 180명 | 미국 | IAM | 노조 측 설명(2015년): 위협·괴롭힘·정치 개입 [7] | 2017 패, 반대 74% [7]; 2018 승 104 대 65 [8] |
| Mercedes-Benz, 밴스 AL | 1 | 데이터상 없음 | 없음 | 독일 | UAW | 반노조 캠페인(분석가 평가) [5] | 2024 패 2,045 대 2,642 [9] |
| Blue Bird, 포트밸리 GA | 2 (재청원) | 2001년 UAW 청원, 투표 전 철회 [10] | 없음 | 미국 | USW (다른 버스 제조사는 UAW가 대표 [11]) | 노조 반대 캠페인, USW가 부당노동행위 혐의 7건 제기 [12] | 2023 승 697 대 435 [13] |
| Electrolux, 스프링필드 TN | 1 | 데이터상 없음 | 없음 | 스웨덴 | Teamsters (2017년 IBEW가 같은 공장에서 조직화 시작 [14]) | 확인 못 함 | 확인 못 함 |

공통점은 결론이 아니라 후속 연구의 가설입니다. 같은 공장의 반복 시도(3곳), 전체 투표에서 진 뒤 단위를 좁혀 이긴
사례(2곳), 사용자 태도의 차이(VW와 메르세데스), 해당 제품의 통상적인 노조와 다른 노조의 청원(2곳)입니다. 단위
규모로 고른 5개 사업장으로는 무엇이 결과를 가르는지 보여 줄 수 없습니다.

출처는 영문 README의 같은 번호 [1]~[14]와 같습니다.

## 5. 구축 현황: 지금까지 확인된 사실

첫 구축에 쓴 NLRB 사건 스냅샷(labordata 야간 미러, 2026-11-17 다운로드, 최신 접수일 2026-11-16) 기준, 산업·카운티 코딩 이전:

| 사건 유형 | 5개 주, 2013–2025 접수 건수 |
|---|---|
| CA (사용자 대상 혐의) | 14,882 |
| RC (근로자·노조의 대표선출 청원) | 916 |
| RD (대표 해지 청원) | 155 |
| RM (사용자 청원) | 28 |

자리표시자 정리 후 R 사건 사용자 기록의 98.9%에 우편번호가, 84.2%에 도로명 주소가 있으며, 카운티 코딩은 이를
바탕으로 합니다. 이 숫자는 스냅샷마다 달라지며, 매니페스트 해시가 사용한 스냅샷을 고정합니다.
RC 기록 1건(10-RC-305694, 사용자명이 소프트웨어 시험 항목으로 적힘)은 NLRB 시스템 시험 기록으로 보여
`config/prereg.yaml`의 제외 목록으로 모든 표에서 뺐습니다. 남는 RC/RM 사건은 943건입니다.

## 6. 고려사항

- **측정.** NLRB 기록에는 산업 코드가 없습니다. 산업은 OSHA 사업장 매칭, 문서로 확인한 사용자 시드 파일, 수작업 검토로
  정합니다. 코드는 신뢰 등급과 검토자 이니셜이 모두 있을 때만 검토 완료로 세고, 주 분석에는 High/Medium 코딩만 들어가며
  미분류 비율을 보고합니다. 카운티는 주소, 우편번호, 행정구역 관계로 등급을 매겨 정합니다. 1차 산업 제안은 AI 도구(Claude,
  Anthropic)의 도움을 받아 사건 기록과 공개 문서로 작성했고, 모든 코드는 저자가 정합니다. 2015~2025년 RC 청원에서 코딩
  전에 10% 블라인드 표본을 봉인했습니다. 블라인드 사건은 별도의 권고 검토 파일을 보며 코딩했으므로, 일치도는 제안 없이 한
  코딩이 아니라 그 검토와 봉인된 제안 사이의 일치로 보고합니다. 76건 전체와, 같은 사용자의 다른 사건에서 제안이나 초안이
  보이지 않은 사건을 따로 보고합니다([코딩 매뉴얼](docs/CODING_MANUAL.md) 7절). 결과를 좌우하는 86건(대상 산업군과 경계
  사례)은 검토표를 본 뒤 제안된 산업군을 일괄 수용해 정했으며, 행별 출처 확인 기록은 없습니다.
- **한계: 코더 1인.** 두 번째 코더를 두지 않았습니다. 모든 산업 코드와 경계 판단이 코더 한 명에게서 나왔으므로 사람
  사이의 일치도와 카파를 보고할 수 없습니다(프로토콜 v2.3 (c)항; 매뉴얼 8절의 절차는 실행하지 않았습니다). 블라인드
  점검은 그 코더와 보조 제안을 비교한 것이며 두 번째 코더를 대신하지 않습니다. 이것이 이 연구의 가장 큰 한계이며,
  경계 사례 민감도와 사건 수 범위가 두 번째 판독이 가장 중요한 사례에 결과가 얼마나 기대는지 보여 줍니다.
- **경계 사례.** 항공기 정비와 오버홀, 소재 기준 부품과 자동차 부품, 공장이나 군 기지 안에서 일하는 도급업체처럼 분류
  경계에 걸친 사업장이 있습니다. 이들에 대한 규칙은 코딩이 끝나기 전에 매뉴얼에 고정하고, 결과는 이 사건들을 뺀 경우와
  함께 보고하며, 중단 규칙 옆에 사건 수의 범위를 적습니다.
- **청원 제기 단계의 선택.** RC 청원은 단위 근로자 30% 이상의 서명이 있어야 제기할 수 있습니다
  ([NLRB](https://www.nlrb.gov/reports/nlrb-case-activity-reports/representation-cases/intake/representation-petitions-rc)). 결과변수는 청원에 이른 조직 활동을 셀 뿐, 조직화 관심 자체를
  세지 않습니다. 그보다 앞서 멈춘 활동이나 자발적 승인으로 끝난 활동은 보이지 않습니다. Cemex 이후에는 이 활동의 일부가
  RM 청원으로 나타나므로, 2023년 3분기~2025년 4분기의 RC + RM을 본문에 보고합니다.
- **비공개 처리.** QCEW는 작은 셀의 고용·임금을 공개하지 않으며, 이런 셀은 무작위가 아닙니다. 사업장이 적고 한 사용자가
  지배적인 경우가 많습니다. 비공개 설명변수는 결측으로 다루고, 사건 가중 결측 비율을 중단 규칙으로 두며, 결측 지시변수와
  대체 전략을 함께 보고합니다. Census QWI로 채우는 점검은 명세해 두었지만, 동결 전에 구현·검증된 경우에만 실행합니다.
- **적은 건수.** 이 단위에서 청원은 드뭅니다. 타당성 단계가 추정 전에 정밀도를 시뮬레이션해 보고합니다. 정밀도나 설명변수
  결측 문제는 사전에 정한 순서대로 연 단위나 주 단위 패널로 물러서 해결하고, 사건 수 부족은 코딩을 더 해야만 해결되며
  그래도 모자라면 기술 통계만 보고합니다. H4는 사건 20건 이상인 산업군이 둘 이상일 때만 추정합니다.
- **사업장 규모.** 오프셋은 사업장 수를 세므로, 대형 조립공장 하나가 있는 셀과 작은 부품업체 하나가 있는 셀이 같은 무게를
  갖습니다. 고용 오프셋과, 청원 단위 규모를 결과변수로 쓴 결과를 민감도로 보고합니다.
- **해석.** 효과가 아니라 연관입니다. 공장 신설·증설·감원은 고용, 임금, 조직 활동을 함께 움직이고, 혐의와 청원은 같은
  조직 활동을 함께 반영할 수 있습니다. 연-분기와 주 고정효과는 공통 충격을 흡수하지만 한 셀에만 오는 충격은 흡수하지
  못합니다. 귀무가설을 기각하지 못한 것은 연관이 없다는 증거가 아닙니다.
- **설명과 예측.** 계수가 유의해도 예측이 나아지지 않을 수 있고, 그 반대도 가능합니다. 보조 롤링 오리진 점검은
  2018–2023년 각 연도를 그 이전 자료로만 예측해, 설명변수가 기준 모형(고정효과와 추세)보다 표본 밖 점수를 개선하는지
  보고합니다. 홀드아웃은 쓰지 않으며, 모형 선택에도 쓰지 않습니다.
- **기간 효과.** Cemex 결정(2023년 8월), 2024년 남부 자동차 선거, 2025년 연방정부 셧다운(NLRB 사건 처리가 2025년
  10월 1일부터 11월 12일까지 중단; [NLRB](https://www.nlrb.gov/news-outreach/news-story/despite-hurdles-board-and-general-counsel-report-favorable-case-processing))은
  사전에 정한 분할과 표지 변수로 다룹니다.

## 7. 재현 방법

Python 3.10 이상 필요(3.13에서 검증).

```bash
git clone https://github.com/yechansota/NLRB_RC_Southern_Manufacturing.git
cd NLRB_RC_Southern_Manufacturing
conda create -n nlrb-rc python=3.12 -y && conda activate nlrb-rc
pip install -r requirements.txt
export CONTACT_EMAIL="you@example.org"     # 연방 사이트에 스크립트 요청자를 밝힘
export BLS_API_KEY="your-key"              # 선택(무료 BLS API v2 키)

python run_pipeline.py --stage data        # 모든 입력 다운로드, data/raw/MANIFEST.csv 작성
python run_pipeline.py --stage build       # 사건 → 카운티 → NAICS → QCEW → CPI → 패널
#   NAICS 코딩(docs/CODING_MANUAL.md): data/manual/naics_review.csv에 입력하거나, RC/RM 사건은
#   python scripts/extract_rc_rm.py && python scripts/build_coding_workbook.py 실행 후
#   data/manual/naics_review_RC_RM.xlsx에 입력(봉인된 블라인드 사건 먼저, 그다음 python scripts/assist_suggestions.py unseal;
#   청원서 4a/4b: python scripts/fetch_industry_evidence.py all; 행별 확인 시트 반영: python scripts/apply_verification.py
#   --file 파일; 두 번째 코더: python scripts/second_coder.py draw,
#   build, 두 코더가 모두 끝나면 agree); 그 후 다시 구축:
python run_pipeline.py --stage build
python run_pipeline.py --stage feasibility # outputs/feasibility/feasibility_report.md 확인
python scripts/freeze.py                   # 프로토콜 동결; 중단 규칙 실패 시 거부
#   (대체 경로: 모든 RC 사건을 검토한 뒤에도 코딩 한정 규칙이 실패하면 python scripts/freeze.py --descriptive;
#   이때 모형 단계는 모형 대신 outputs/descriptive/를 씁니다)
python run_pipeline.py --stage models      # 모형, 검증, 그림, 감사 (또는 기술통계 표)
```

공개할 때는 `python scripts/prepare_github.py --include-coding`을 실행합니다. 프로젝트 옆에 공개용 사본(코드, 설정, 문서,
그림, 집계 산출물, 그리고 이 옵션을 주면 RC/RM 코딩 워크북)을 만들고, 원자료 다운로드, 중간 데이터, 워크북 백업, 사건 단위
검토 파일이 섞이면 내보내기를 거부합니다.

각 단계의 콘솔 출력은 `results_log.txt`에 이어 붙습니다. RC/RM 사건과 그 원자료만 따로 뽑으려면
`python scripts/extract_rc_rm.py`를 실행합니다(결과는 `data/extracts/rc_rm/`, git 제외). 다운로드가 막히면
[`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md)의 수동 절차를 따르십시오. 테스트(`python -m pytest -q`)는 원자료와 같은 형식의 합성 입력으로 동결과 검증까지 포함한 전체
파이프라인을 처음부터 끝까지 실행합니다.

## 8. 저장소 구성

| 경로 | 역할 |
|---|---|
| `config/prereg.yaml` | 모든 분석 선택(단일 기준 문서) |
| `config/lexicon.yaml` | NAICS 선별용 키워드 사전 |
| `src/download.py` | 공개 원천 다운로드 |
| `src/nlrb_cases.py` | 사건 마스터, 사용자·주소 파싱, 혐의 조항, 캠페인 에피소드 |
| `src/geocode.py` | 방법·신뢰 등급을 붙인 카운티 배정 |
| `src/naics_coding.py` | OSHA ITA 매칭, 시드 파일, 키워드 선별, 검토 시트 병합 |
| `src/assist.py` | 보조 제안: 블라인드 표본, 봉인, 노출 기록, 코더 일치도 |
| `src/second_coder.py` | 두 번째 코더: 표본, 근거만 담은 워크북, 조정 전 일치도 |
| `src/petition_evidence.py` | 공개 NLRB 문서에서 청원서 4a/4b와 결정문 사업 설명 추출 |
| `src/qcew.py`, `src/cpi.py` | 경제 마스터(비공개 처리, 335R, 분기 CPI) |
| `src/panel.py` | 패널 구성(Plan A/B/C), 분기 인덱스 기준 시차, 선행 기간 집계 |
| `src/feasibility.py` | 중단 규칙, 정밀도 시뮬레이션, 결과변수 없는 기술 통계 |
| `src/models.py` | 모형 사다리, 주 모형, 가설(Holm), 민감도 명세 41개 |
| `src/validation.py` | 시점 외 검증, 롤링 오리진 점검 |
| `src/figures.py` | 그림(라이트/다크)과 CSV 쌍둥이 |
| `src/audit.py` | 독립 재계산 점검 |
| `scripts/` | 다운로드 점검과 매니페스트, 동결·검증, RC/RM 원자료 추출, 코딩 워크북, 보조 제안(추출·봉인·노출·해제), 두 번째 코더, 청원서 근거 수집, 검증 시트, 공개용 사본, 동결 후 탐색 지도·캠페인 표 |
| `docs/` | 프로토콜, 데이터 출처, 코딩 매뉴얼, 데이터 사전, 포트폴리오 요약 |
| `data/manual/` | 수작업 코딩 입력(검토 시트, 시드 파일, 카운티 수정값) |
| `outputs/exploratory/` | 동결 후 탐색 집계와 표(변경 기록 DL-3~DL-5) |
| `tests/` | 단위 테스트와 합성 입력 전 과정 실행 |

## 9. 출처

- CBS News/AP (2024). Volkswagen workers vote for union in Tennessee. https://www.cbsnews.com/news/vw-volkswagen-uaw
- PBS NewsHour/AP (2024). Employees at Alabama Mercedes plants vote 56 percent against union. https://www.pbs.org/newshour/amp/politics/employees-at-alabama-mercedes-plants-vote-56-percent-against-union-slowing-uaw-effort-in-south
- Ball, N. K. (2023). The NLRB's *Cemex* decision and its implications. ABA Labor & Employment Law News. https://www.americanbar.org/groups/labor_law/publications/labor_employment_law_news/fall-issue-2023/the-nlrb-cemex-decision-and-its-implications/
- Ashenfelter, O., & Pencavel, J. H. (1969). American trade union growth: 1900–1960. *Quarterly Journal of Economics*, 83(3), 434–448. https://doi.org/10.2307/1880530
- Hirschman, A. O. (1970). *Exit, Voice, and Loyalty*. Harvard University Press. https://www.hup.harvard.edu/books/9780674276604
- 29 U.S.C. § 158, Unfair labor practices. https://www.law.cornell.edu/uscode/text/29/158
- Santos Silva, J. M. C., & Tenreyro, S. (2006). The log of gravity. *Review of Economics and Statistics*, 88(4), 641–658. https://doi.org/10.1162/rest.88.4.641
- Wooldridge, J. M. (1999). Distribution-free estimation of some nonlinear panel data models. *Journal of Econometrics*, 90(1), 77–97. https://doi.org/10.1016/S0304-4076(98)00033-5
- Allison, P. D., & Waterman, R. P. (2002). Fixed-effects negative binomial regression models. *Sociological Methodology*, 32, 247–265. https://doi.org/10.1111/1467-9531.00117
- Kleiber, C., & Zeileis, A. (2016). Visualizing count data regressions using rootograms. *The American Statistician*, 70(3), 296–303. https://doi.org/10.1080/00031305.2016.1173590
- Czado, C., Gneiting, T., & Held, L. (2009). Predictive model assessment for count data. *Biometrics*, 65(4), 1254–1261. https://doi.org/10.1111/j.1541-0420.2009.01191.x
- Shmueli, G. (2010). To explain or to predict? *Statistical Science*, 25(3), 289–310. https://doi.org/10.1214/10-STS330
- Tashman, L. J. (2000). Out-of-sample tests of forecasting accuracy: an analysis and review. *International Journal of Forecasting*, 16(4), 437–450. https://ideas.repec.org/a/eee/intfor/v16y2000i4p437-450.html
- BLS QCEW open data layout and disclosure code: https://www.bls.gov/cew/additional-resources/open-data/csv-data-slices.htm
- BLS, 2018 CPI geographic revision (division indexes, December 2017 = 100): https://www.bls.gov/regions/west/factsheet/2018cpigeorevision.htm
- BLS, 2025 shutdown impact on the CPI: https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm
- NLRB (2026). FY 2026 case processing report. https://www.nlrb.gov/news-outreach/news-story/despite-hurdles-board-and-general-counsel-report-favorable-case-processing
- labordata/nlrb-data: https://github.com/labordata/nlrb-data
- OSHA Injury Tracking Application data: https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data

## 저자
**Yechan (Sean) Kim** · [GitHub @yechansota](https://github.com/yechansota) · 관련 저장소: [NLRB-EXIT-VOICE-GEO](https://github.com/yechansota/NLRB-EXIT-VOICE-GEO)
