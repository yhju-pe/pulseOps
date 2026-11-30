# 진행 상황

최종 갱신: 2026-11-30

## 현재 상태

- Sprint 0(P-01 PoC, H-01 하네스, O-01 오픈소스 도입)이 끝났다. **서비스 기능 개발은 시작하지 않았다.**
- 다음 작업: **E-01 통신 상태 판정** (SPRINT.md). 개발자 확인 후 착수한다.
- Git: 브랜치 `yhju/포트폴리오`, 초기 커밋 뒤의 모든 파일이 **미커밋**이다. 원격 push 없음.

## 최근 검증 (2026-11-30, 이 PC)

| 명령 | 결과 | 종료 코드 |
|---|---|---|
| `npm run bootstrap` | 설치 단계 전부 성공 | 0 |
| `npm run doctor` | PASS 11, FAIL 0, WARN 1, NOT_IMPLEMENTED 1 | 2 |
| `npm run verify` | PASS 5(하네스, ruff, mypy, pytest 24, e2e probe 2), FAIL 0, NOT_IMPLEMENTED 5 | 2 |
| `npm run smoke` | PASS 12, FAIL 0, NOT_IMPLEMENTED 10 | 2 |
| `npm run dev -- -Seconds 8` | 종료 후 남은 프로세스 0 | 0 |

게이트가 실패하는지도 임시 복사본에 결함을 넣어 확인했다: 린트·타입·pytest·알람 등급·skip 표시·깨진 링크·
미보고 검증 ID·`.env`·격리 해제 창·프론트 lint 실패는 FAIL, venv·node_modules 부재는 BLOCKED.
깨끗한 복사본(공백 포함 경로)에서 bootstrap → verify 재현도 확인했다.

### 종료 코드 2의 원인

| 항목 | 해소 작업 |
|---|---|
| frontend typecheck/lint/test/build, ELEC-01~03, electron app | UI-01 |
| EPICS-06, STATE-08 | E-01 |
| ELEC-04~06 | BR-01 |
| STATE-09, E2E-01~08 | UI-02 |
| DATA-01 | DB-01 |
| E2E-09 | DB-02 |

## 환경

| 항목 | 값 |
|---|---|
| OS / Shell | Windows 11, Windows PowerShell 5.1 (코드페이지 949) |
| PC의 Node / npm | 22.22.3 / 10.9.8. nvm-windows에 20, 18, 16, 14 공존 — 전환하지 않음 |
| Electron 내장 | Electron 45.5.0, **Chromium 156.0.8078.109**, Node 24.22.3 |
| Python | 3.13.1 (`backend\.venv`). PC에 2.7도 있음 |
| EPICS | caproto 1.3.0. EPICS Base, C++ 빌드 도구, WSL 배포판 없음 |
| 사용자 `.npmrc` | `python=python2.7` (변경하지 않음. 네이티브 모듈 회피) |
| MCP·도구 | Serena 미사용. Playwright MCP 없음(npm의 Playwright 사용). `gh` 없음 |

## 차단 요소

현재 작업을 막는 BLOCKED 항목은 없다.

## 개발자 확인 필요

- DECISIONS.md의 **제안** 상태 항목: D-01, D-03, D-04, D-05, D-10, D-11, D-17
- 현재 변경의 커밋 여부

## 알아둘 것 (다음 작업자)

- smoke에서 IOC를 강제 종료할 때 caproto 클라이언트 traceback은 `.logs\smoke-caproto.log`에 남는다.
  EPICS-04/05가 통과하면 종료 시점의 잔여 이벤트다. 실패하면 이 파일부터 본다.
- 읽기 전용 PV에 쓰면 응답 없이 클라이언트가 타임아웃된다 (BR-01 명령 처리에 영향).
- 검수는 일반 서브에이전트로 1회 수행해 지적을 반영했다. `.claude/agents/reviewer.md`라는 이름의
  에이전트 호출은 아직 시험하지 않았다 (새 세션에서 인식되는지 확인).
- 프로젝트 스킬 6개는 Claude Code의 스킬 목록에 인식됨을 확인했다 (2026-11-30). 실제 호출 효과는 미측정.
- Impeccable `detect`는 보류(UI-02에서 재검토).

## 작업 기록

| 작업 | 결과 | 핵심 |
|---|---|---|
| P-01 | 완료 | 실제 CA 발행·구독·재연결. 원리는 LEARNING.md |
| H-01 | 완료 | 진입점, 문서, 스크립트, smoke. 검수에서 프론트 검사 명령 오류 등을 발견해 수정 |
| O-01 | 완료 | 오픈소스 6종 검토, Playwright probe, 프로젝트 스킬 6개. 상세는 OPEN-SOURCE.md |
