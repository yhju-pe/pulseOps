# PulseOps — 에이전트 공통 진입점

모든 AI 코딩 에이전트는 이 파일에서 시작한다. 상세 내용은 링크한 문서에만 둔다.

## 목적

Electron · React · TypeScript · Python · EPICS 기반의 서버/네트워크 모니터링 데스크톱 앱.
개인 포트폴리오이며, **개발자가 전체 코드와 구조를 직접 설명할 수 있어야 한다.**
MVP 범위는 [PROJECT.md](docs/PROJECT.md)를 따른다.

## 작업 시작

1. [SPRINT.md](docs/SPRINT.md)와 [PROGRESS.md](docs/PROGRESS.md)를 읽는다.
2. `git status`로 남아 있는 변경을 확인한다.
3. 지금 작업에 필요한 문서만 추가로 읽는다.

| 필요한 정보 | 문서 |
|---|---|
| 요구사항, 상태·버튼·장애 규칙 | [PROJECT.md](docs/PROJECT.md) |
| 모듈, 프로세스, 데이터 흐름 | [ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| PV 이름·타입·알람 | [PV-SPEC.md](docs/PV-SPEC.md) |
| 코드·Git 규칙 | [CONVENTIONS.md](docs/CONVENTIONS.md) |
| 검증 항목과 성공 기준 | [TEST-PLAN.md](docs/TEST-PLAN.md) |
| 결정과 이유 | [DECISIONS.md](docs/DECISIONS.md) |
| 동작 원리, 학습 내용 | [LEARNING.md](docs/LEARNING.md) |
| 외부 오픈소스의 적용 범위와 이유 | [OPEN-SOURCE.md](docs/OPEN-SOURCE.md) |

## 명령 (Windows PowerShell, 저장소 루트)

| 명령 | 용도 |
|---|---|
| `npm run bootstrap` | 프로젝트 로컬 의존성 설치 |
| `npm run doctor` | 환경 검사 (변경 없음) |
| `npm run dev` | 테스트 대상 + 앱 실행 (`-- -NoUi`: IOC + 구독자) |
| `npm run verify` | 하네스 검사, 린트, 타입, 테스트, Playwright, 빌드 |
| `npm run smoke` | 실제 EPICS 통신과 상태 동작 검증 |
| `npm run test:e2e` | Playwright만 실행 (먼저 `npm run build`) |
| `npm run screenshots` | `docs/images` 다시 만들기 |
| `npm run web-guidance -- search "<질의>"` | 웹 가이드 조회 (UI 작업에서만) |

종료 코드: `0` 전부 통과, `1` 실패, `2` 미완성(BLOCKED/NOT_IMPLEMENTED 있음).
현재 어떤 항목이 `2`의 원인인지는 PROGRESS.md에 있다.

## 제약

- 스택: Electron/electron-vite, React, TypeScript, Tailwind/shadcn, Zustand, Recharts,
  Python(requests, socket, caproto), Electron IPC + JSON stdio, SQLite, Vitest, pytest
- 화면의 실시간 값은 실제 EPICS Channel Access를 거친다.
- Renderer: `nodeIntegration: false`, `contextIsolation: true`
- 서비스 상태와 모니터링 통신 상태를 섞지 않는다.
- TypeScript: 화살표 함수, **옵셔널 체이닝(`?.`)과 `var` 금지**

## 작업 루프

작업은 SPRINT.md의 ID 하나 단위로 진행한다.

| 단계 | 할 일 | 통과 조건 |
|---|---|---|
| PLAN | 범위, 대상 파일, 테스트 시나리오, 완료 조건 확인 | SPRINT.md에 조건이 있다 |
| INSPECT | 관련 코드·문서 탐색, 영향도와 재사용 확인 | 추측이 아닌 코드 확인 |
| IMPLEMENT | 범위 내 최소 구현, 작은 단위 | 범위 밖 리팩터링 없음 |
| TEST | 단위·통합 테스트 작성, 필요하면 실제 실행 | 새 동작을 검증하는 테스트가 있다 |
| REVIEW | 아래 점검표. 가능하면 `reviewer` 에이전트 | 지적 사항 정리 |
| FIX | 근본 원인 수정 | 테스트 기준을 낮추거나 지우지 않는다 |
| VERIFY | `npm run verify`와 `npm run smoke`를 **다시** 실행 | FAIL 0, 해당 작업의 검증 ID가 PASS |
| COMPLETE | 문서 갱신과 보고 | 아래 완료 조건 |

REVIEW 점검표: 요구사항 충족, 상태 전환, 통신 장애·예외 처리, 리소스 누수,
프로세스 종료·재연결, Electron 보안, 불필요한 복잡성.

### 스킬

해당 단계·조건일 때 그 파일 하나만 읽는다. 루프에 단계를 추가하지 않으며, 같은 단계에서 다시 실행하지 않는다.
Claude Code는 자동으로 인식하고, 다른 에이전트는 링크를 직접 읽는다. 이 문서와 스킬이 다르면 이 문서가 우선한다.

| 스킬 | 언제 | 역할 |
|---|---|---|
| [pulseops-tdd](.claude/skills/pulseops-tdd/SKILL.md) | 동작을 만들거나 고치기 전 (IMPLEMENT) | 서버, 화면, DB |
| [pulseops-debugging](.claude/skills/pulseops-debugging/SKILL.md) | 실패·버그 수정 전 (FIX) | 전체 |
| [pulseops-review](.claude/skills/pulseops-review/SKILL.md) | REVIEW | 검수 |
| [pulseops-completion](.claude/skills/pulseops-completion/SKILL.md) | 완료 보고·커밋 전 (VERIFY) | 전체 |
| [pulseops-react](.claude/skills/pulseops-react/SKILL.md) | React, store, IPC 구독, 차트 | 화면, 검수 |
| [pulseops-ui](.claude/skills/pulseops-ui/SKILL.md) | 레이아웃, CSS, 상태 표시, 접근성 | 화면, 검수 |

외부 플러그인·스킬·MCP는 내용 검토와 개발자 승인 없이 설치하지 않는다. Serena는 사용하지 않는다.

### 반복 제한

- 같은 문제의 수정 시도는 **3회**까지. 3회 실패하면 로그와 원인을 다시 조사해 접근을 바꾸고,
  시도 내용을 PROGRESS.md에 적는다. 바꾼 접근도 실패하면 BLOCKED로 두고 개발자에게 알린다.
- 환경·권한·외부 의존성 문제는 BLOCKED로 기록하고, 의존하지 않는 작업을 계속한다.

### 완료 조건

- SPRINT.md의 완료 조건을 모두 충족했다.
- 이번 작업에서 실행한 검증 결과가 근거다. 과거 실행 결과를 재사용하지 않는다.
- 실행하지 않은 것, 확인하지 못한 것을 명시한다.

### 작업 종료 시 갱신

| 문서 | 언제 |
|---|---|
| PROGRESS.md | 항상 (세션 종료 전에도) |
| SPRINT.md | 작업 상태가 바뀔 때 |
| TEST-PLAN.md, smoke_test.py, tests/e2e | 검증 항목이 추가·구현될 때 |
| OPEN-SOURCE.md | 외부 코드·지침을 추가·갱신·제거하거나 효과를 확인했을 때 |
| DECISIONS.md | 설계를 결정했을 때 |
| ARCHITECTURE.md, PV-SPEC.md | 구조나 PV가 바뀔 때 |
| LEARNING.md | 개발자가 알아야 할 동작 원리가 생겼을 때 |

보고 항목: 구현 내용, 변경 파일, 실행 명령과 결과, 설계 결정, 남은 문제, 다음 작업,
개발자가 이해해야 할 핵심.

## 역할

| 별칭 | 담당 | 주 대상 |
|---|---|---|
| 기획 | 요구사항, 범위, 설계, 스프린트 | `docs/` |
| 레거시 | 기존 코드 조사, 영향도 분석 (읽기 전용) | 전체 |
| 화면 | Renderer, React | `src/renderer/` |
| 서버 | 수집기, IOC, PV client, Electron main/preload, IPC | `backend/`, `src/main/`, `src/preload/` |
| DB | SQLite, 데이터 모델, 장애 이력 | `backend/pulseops/db*` |
| 검수 | 리뷰, 테스트, 보안, 통합 검증 | `tests/`, 전체 (리뷰는 읽기 전용) |

- 기본은 한 에이전트가 역할을 순서대로 수행한다.
- 서브에이전트는 서로 독립적인 작업이나 분리된 리뷰에만 쓰고, 같은 파일을 동시에 수정하지 않는다.
- 공유 규칙(상태·표시·검증)은 `src/shared/`에 두고 테스트한다.

## 금지 / 승인 필요

개발자 승인 없이 하지 않는다: 아키텍처·스택의 큰 변경, 데이터 삭제, `git push`, 배포,
`reset --hard`·강제 덮어쓰기, 전역 설치, `nvm use`, 사용자 설정 파일 변경.

하지 않는다: 검증 생략 후 성공 보고, 확인하지 않은 도구를 썼다고 보고,
실제 서버에 부하·장애를 주는 테스트, 개인정보·회사 서버 정보·비밀 값 기록과 커밋,
테스트 데이터를 실제 측정값처럼 표시, 사용자의 기존 변경 덮어쓰기.
