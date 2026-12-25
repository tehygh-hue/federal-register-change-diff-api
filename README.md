# Federal Register Change-Diff Decision API

**Track 3 — 해외 마이크로 B2B·개발자용 유료 API (RapidAPI / API.market / Zyla) 4호 실물.**

공식 무인증 **Federal Register API v1**(미국 연방관보, 퍼블릭 도메인)을 이용해 **RIN→도켓 패밀리 기반의
발효일(`effective_on`)·의견마감일(`comments_close_on`) 변경 디프**를 실시간 REST API / MCP 툴로 제공한다.
Apify 5호(`federal-register-change-monitor`)의 규제 도메인 지식(RIN 패밀리, 변경 유형 분류, 일수 델타)을
스테이트리스 API로 옮긴 의사결정 레이어 — 단순 검색이 아니라 **`compliance_urgency_score`(0~100)** 로 우선순위를 매긴다.

> Informational only — not legal advice. Independent tool, not affiliated with the U.S. Office of the Federal Register or GPO.

## 라이브 서비스 · 배포 상태 (2026-12-25)

| 항목 | 값 |
| --- | --- |
| Base URL | https://federal-register-change-diff-api.onrender.com |
| 헬스 체크 | https://federal-register-change-diff-api.onrender.com/health — HTTP 200 `{"status":"ok", ...}` (2026-12-25 실측) |
| 문서 / OpenAPI | https://federal-register-change-diff-api.onrender.com/docs · https://federal-register-change-diff-api.onrender.com/openapi.json (저장소 `docs/openapi.json`이 정본 · 2026-12-25 갱신, 다음 Render 배포 후 라이브 `/openapi.json`에 반영) |
| API.market | https://api.market/store/workflowrefugee/federal-register-change-diff — **In Review** (2026-12-24 재제출 · 승인 전에는 404) |
| MCP 엔드포인트 | https://prod.api.market/api/mcp/workflowrefugee/federal-register-change-diff (API.market 승인 후 활성) |
| 카탈로그(허브) | https://tehygh-hue.github.io/b2b-api-mcp-hub/#federal-register-change-diff |

### 빠른 실행 (라이브)

```bash
curl -s "https://federal-register-change-diff-api.onrender.com/v1/changes?days=30&limit=10"
```

위 Render URL로 직접 호출하면 인증 헤더 없이 동작한다(2026-12-25 실측). API.market 게이트웨이 경유 시에는 API.market 대시보드가 알려준 인증 헤더를 붙인다.

### 요금제 (API.market, 2026-12-24 기준)

| 플랜 | 가격 | 호출 한도 | 초과 처리 | 대상 |
| --- | --- | --- | --- | --- |
| **Free trial** | $0 | 50 calls / 7일 | HARD — 초과 호출 없음 | 평가용, 엔드포인트 5개 전부 |
| **Pro** | $19 / mo | 1,000 calls / mo | HARD | Regulatory-affairs teams, weekly change sweeps, Slack bots |
| **Ultra** | $49 / mo | 5,000 calls / mo | HARD | Legal/compliance automation, daily agent polling |

RapidAPI 리스팅 초안(`RAPIDAPI_LISTING.md`)의 사다리는 별도다: Free 20/mo · Pro $19/mo 1,000 · Ultra $49/mo 5,000 (아직 미제출).

## 엔드포인트

| Method | Path | operationId (MCP 툴명) | 설명 |
| --- | --- | --- | --- |
| GET | `/health` | `health_check` | 헬스 체크 |
| GET | `/`, `/openapi.json`, `/docs` | `service_index` / — | 서비스 인덱스(+스코어링 모델) / OpenAPI 3.1 스키마 / Swagger UI |
| GET | `/v1/changes` | `federal_register_changes` | 최근 N일(기본 30일, RULE+PRORULE) 문서를 패밀리로 묶어 발효일·의견마감일 디프 + 변경 유형 + 긴급도 점수, 점수순 반환 |
| GET | `/v1/rin-timeline` | `rin_change_timeline` | RIN 하나의 전체 문서 타임라인(오래된→최신) + 문서별 디프·델타·긴급도, `latest_change`, 현 상태 요약 |
| GET | `/v1/deadlines` | `regulatory_deadline_radar` | 앞으로 N일(기본 30일) 안의 발효일 마감 + 의견마감(코멘트) 마감 레이더, 긴급도순 |

모든 비즈니스 엔드포인트는 **GET + 쿼리 파라미터**(평문 JSON 응답). 모든 응답은 공통 봉투:
`api_version`, `service`, `endpoint`, `request_id`, `generated_at`, `query`, `summary`, 결과 레코드, `evidence`, `disclaimer`.

### `GET /v1/changes` 주요 파라미터

| 파라미터 | 기본 | 설명 |
| --- | --- | --- |
| `days` | 30 | 발행일 창 길이(1~365). `since`/`until`(YYYY-MM-DD)로 직접 지정 가능 |
| `rin` / `agency` / `cfr_title` / `cfr_part` / `keyword` | — | RIN, 기관 slug(쉼표 다중), CFR 제목·파트, 전문 검색어(따옴표 구문) |
| `document_type` | `RULE,PRORULE` | `RULE`, `PRORULE`, `NOTICE`, `PRESDOC`, `ALL` (쉼표 다중) |
| `significant_only` | false | E.O. 12866 significant 문서만 |
| `change_type` | — | `new, related_action, effective_date_changed, comment_deadline_changed, delay_notice, withdrawn, partially_withdrawn, correction` 중 필터 |
| `min_urgency` | 0 | `compliance_urgency_score` 하한 |
| `resolve_history` / `max_history_lookups` | true / 40 | 창 안에 문서 1건뿐인 패밀리는 RIN/도켓 과거 이력으로 역추적해 디프(최대 40건, 5스레드 병렬) |
| `max_documents` / `limit` | 500 / 25 | 스캔 문서 상한 / 반환 건수 |
| `as_of` | 오늘(미국 동부시간) | 일수 계산 기준일 고정(YYYY-MM-DD, 과거 재현용) |

### 변경 유형 (`change_types[]`)

| 값 | 의미 |
| --- | --- |
| `new` | 패밀리 타임라인의 첫 문서(새 룰메이킹) |
| `related_action` | 같은 패밀리의 후속 문서(앞선 문서 존재) |
| `effective_date_changed` | 직전 패밀리 문서의 발효일과 다름 — `effective_date_change{previous,current,delta_days,direction}` (`delayed`/`accelerated`) |
| `comment_deadline_changed` | 직전 패밀리 문서의 의견마감일과 다름 — `comment_deadline_change{...}` (`extended`/`shortened`) |
| `delay_notice` | 제목/action에 지연·연기·정지·유예·중지 신호 (`delay_signal_terms[]`에 원 신호어) |
| `withdrawn` | 규칙 전체 철회 — 발효되지 않음, 발효일 델타 없음 |
| `partially_withdrawn` | 일부 개정지시만 철회 — `partial_withdrawal{affected_instructions,affected_parts}`(예: 2026-24612 → 1, 2, 5만 철회), 나머지는 시행일 확인·유지. 전면 중단 안내 금지 |
| `correction` | 정정 문서 (`correction_of` 설정 또는 action/제목이 "…; Correction"으로 끝남) |

- "extension/reopen" 같은 약한 신호는 제목/action에 `comment period`·`deadline`·`effective date`·`compliance date`
  같은 맥락이 있을 때만 `delay_notice`로 본다("Extensions of Credit" 같은 오탐 제거). 의견마감 연장은
  `comment_deadline_changed`로 분류한다.
- `data_warnings[]`: 지연 문구가 있는데 구조화된 `effective_on`이 오히려 앞당겨진 경우(연방관보 API가 연기 고시에
  원래 발효일을 남기는 경우가 있음), 1년 초과 델타 등 검증이 필요한 레코드에 경고를 붙이고 `dates_text`/`action` 원문을 함께 준다.

## `compliance_urgency_score` 산출 로직 (v1.0, 결정적·감사 가능)

```
compliance_urgency_score = min(100, base_event + timing_pressure + scope_boost)

base_event (문서의 변경 이벤트 중 가장 강한 것 하나)
  effective_date_changed & EARLIER (accelerated)   50
  effective_date_changed & LATER   (delayed)       45
  delay_notice                                     45
  withdrawn                                        35
  partially_withdrawn                              30
  correction                                       35
  comment_deadline_changed & SHORTENED             55
  comment_deadline_changed & EXTENDED              30
  new                                              20
  related_action                                   15

timing_pressure (발효일·의견마감일 중 점수가 큰 쪽)
  effective_on:  in effect/passed 20 · 0–7일 50 · 8–14일 40 · 15–30일 28 · 31–60일 15 · 61–90일 8 · 90일+ 0
  comments_close_on: 0–3일 45 · 4–7일 35 · 8–14일 22 · 15–30일 12 · 31–60일 5 · 60일+ 0

scope_boost (상한 20)
  E.O. 12866 significant (significant=true)  +15
  final rule (type RULE)                      +5

밴드:  critical 85–100 · high 60–84 · medium 40–59 · low 20–39 · informational 0–19
조치:  critical ACT_NOW · high REVIEW_NOW · medium PLAN_ACTION · low MONITOR · informational INFORMATIONAL
```

- 각 레코드에 `urgency.components`(base_event / timing_pressure / scope_boost / raw_total / capped)와 `reasons[]`,
  `action_required{code, priority, summary, steps[]}`가 함께 온다.
- `/v1/deadlines`는 같은 `timing_pressure` + `scope_boost`에 **마감 기본점 20**(effective/comment 동일)을 더한다.
  예: significant final rule 발효 8일 전 → 20 + 40 + 20 = 80 (high). 의견마감 5일 전 제안규칙 → 20 + 35 = 55 (medium).
- 예시: 발효일이 10일 뒤로 당겨진 지연고시(final rule) → 50 + 40 + 5 = 95 (critical).
  의견마감 27일 남은 제안규칙의 의견마감 연장(+15일) → 30 + 12 = 42 (medium).
  의견마감 연장·significant → 30 + 12 + 15 = 57 (medium).

## 패밀리(family) 규칙 — 스테이트리스 디프

1. **RIN 우선**: 같은 RIN = 같은 룰메이킹.
   단, 배치 안에서 한 RIN이 서로 다른 도켓 2개 이상을 가지면(FAA 감항지침 RIN 2120-AA64처럼 수천 개의 무관한 AD가
   공유하는 우산 RIN) **도켓별로 분리**한다 → `family_key = "rin:2120-AA64|docket:faa-2026-15302"`.
2. RIN 없음 → 주요 도켓 ID(정규화). 3. 둘 다 없음 → 문서 자체(`doc:…`).
4. 반복성 fisheries `Temporary rule`(action이 "Temporary rule…")은 같은 도켓을 공유해도 단독 패밀리로 둔다
   (서로 무관한 수시 조치라서 발효일 "변경"으로 보이면 오탐).

`/v1/rin-timeline`은 최신 `limit`건(최대 200)만 가져오며, 우산 RIN이면 `warnings[]`로 알리고 도켓 패밀리 안에서만
디프한다. `docket=` 파라미터로 한 룰메이킹만 좁힐 수 있다. `truncated_start`(더 오래된 문서 미조회)면 가장 오래된
반환 문서에 `new`를 붙이지 않는다.

## `GET /v1/deadlines`

- `effective_deadlines[]`: 연방관보 API `conditions[effective_date][gte/lte]` 필터로 앞으로 `days_ahead`일 내 발효일 문서.
- `comment_deadlines[]`: API에 의견마감일 필터가 없으므로 최근 `lookback_days`(기본 60)일간 발행된 `document_type`
  (기본 RULE, PRORULE) 문서를 로컬 스캔해 `comments_close_on`이 창 안인 것만.
- 각 항목: `deadline_type`(effective_date | comment_close), `deadline_date`, `days_remaining`, `compliance_urgency_score`,
  `urgency_band`, `urgency`, `action_required`, 기관·RIN·CFR·링크.
- `summary`: 목록별 건수, 7일 내 임박 건수, 밴드 분포.

## 로컬 실행

```bash
cd monetization_2500/rapidapi-04-federal-register-diff
pip install -r requirements-dev.txt
python3 -m pytest -q                 # 131건 (모의 124 + 라이브 7)
python3 -m pytest -q -m "not live"   # 오프라인 (실제 연방관보 응답 픽스처 재생)
uvicorn app.main:app --reload --port 8000
# http://127.0.0.1:8000/docs
curl -s "http://127.0.0.1:8000/v1/changes?days=30&limit=5"
curl -s "http://127.0.0.1:8000/v1/rin-timeline?rin=3076-AA32"
curl -s "http://127.0.0.1:8000/v1/deadlines?days_ahead=30&limit=5"
python3 scripts/build_docs.py        # docs/openapi.json + docs/SAMPLE_OUTPUT.md 재생성 (전체 pytest + 라이브 캡처)
```

## 배포 (무료)

### Render

저장소 루트에 `render.yaml` 포함 (service name `federal-register-change-diff-api`, free, singapore).
Render → New → Blueprint → 이 저장소 선택:

- Build: `pip install -r requirements.txt`
- Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health: `/health`
- 무료 플랜: 15분 유휴 후 슬립, 첫 요청 ~30–60초 콜드스타트.

### Docker

```bash
docker build -t federal-register-change-diff-api .
docker run -p 8000:8000 -e PORT=8000 federal-register-change-diff-api
```

### 환경변수

| 변수 | 설명 |
| --- | --- |
| `RAPIDAPI_PROXY_SECRET` | (선택) 설정하면 비즈니스 엔드포인트에 `X-RapidAPI-Proxy-Secret` 헤더 필수. RapidAPI Secret Headers와 동일 값. 미설정 시 비활성. `/health`·`/`는 항상 공개. |
| `CACHE_TTL_SECONDS` | (선택) 연방관보 API 응답 인프로세스 캐시 TTL(초), 기본 300. 0이면 비활성. |

## 마켓플레이스 등록

- **RapidAPI** (제출 전 초안): `RAPIDAPI_LISTING.md` + `docs/openapi.json` 업로드 (Free 20/mo · Pro $19/mo 1,000 · Ultra $49/mo 5,000)
- **API.market** (**In Review**, 2026-12-24 재제출): `API_MARKET_LISTING.md` + `docs/openapi.json` (operationId 고정 → MCP 툴 자동 생성, 20% 수수료·당일 정산)
- **Zyla**: 같은 `docs/openapi.json` 사용

## 소스·한계 (정직 고지)

- 단일 공식 소스: FederalRegister.gov API v1 (`https://www.federalregister.gov/api/v1/documents.json`) — 무인증·퍼블릭 도메인.
  로그인·쿠키·HTML 스크레이핑 없음. 상태 저장 없음(무상태), 업스트림 응답만 5분 인프로세스 캐시.
- 날짜는 연방관보 API가 공개한 값 그대로다. 비어 있을 수 있고, 연기 고시인데도 `effective_on`이 원래 날짜로 남아
  있는 경우가 있다(예: Horse Protection Amendments — `dates_text`에는 "further delayed until December 31, 2027").
  이럴 때 `data_warnings[]`와 `dates_text`·`action` 원문을 함께 주므로 원문으로 검증할 것.
- `/v1/changes` 기본 호출(30일 창)은 페이지 ~5회 + 이력 조회 최대 40회(병렬 5)로 라이브 약 3–5초, 캐시 시 ~0.05초.
  창을 좁히거나 `resolve_history=false`로 빠르게 할 수 있다.
- `/v1/deadlines` 의견마감 스캔은 `lookback_days`×`document_type` 범위 안에서만 본다(API에 의견마감일 필터 없음).
- 같은 도켓 아래 반복되는 무관한 조치(예: fisheries Temporary rule)는 단독 패밀리 처리하지만, 일반 도켓 패밀리에서
  서로 다른 조치가 같은 도켓을 공유하면 발효일 변경처럼 보일 수 있다 — 제목·abstract 확인 필요.
- 법률 자문이 아니다. 각 레코드의 `html_url` 원문으로 확인할 것.

## 구조

```
app/main.py        FastAPI 앱, 쿼리 파라미터 정의, 봉투, 선택적 프록시 시크릿 가드
app/diff.py        정규화·패밀리·타임라인 디프·이력 역추적·긴급도 스코어링·3개 엔드포인트 오케스트레이션
app/sources.py     Federal Register API v1 클라이언트(캐시·재시도) + TTL 캐시
tests/test_api.py  pytest 131건 (모의 124 + 라이브 7)
tests/fixtures/    실제 연방관보 API 응답 캡처 (RIN 타임라인 4종, 30일 창 13문서, 발효일 25문서, 의견마감 스캔 27문서, 도켓 이력)
docs/openapi.json  정적 OpenAPI 3.1 스키마 (3곳 마켓 공용)
docs/SAMPLE_OUTPUT.md  실제 라이브 요청/응답 JSON + pytest 결과
scripts/build_docs.py  docs 재생성 스크립트
render.yaml / Dockerfile / requirements.txt / pytest.ini
```
