# 스프린트

상태: TODO / DOING / DONE / BLOCKED. 우선순위 P0이 먼저다.
모든 작업의 공통 완료 조건: `verify`와 `smoke`에 FAIL이 없고, 아래 조건과 검증 ID가 통과하며,
AGENTS.md의 갱신 대상 문서가 반영되어 있다.

## Sprint 0 — 기반

| ID | 역할 | 작업 | 상태 |
|---|---|---|---|
| P-01 | 서버 | PoC: 점검, 상태 머신, Soft IOC, CA 구독, 재연결 | DONE |
| H-01 | 기획·검수 | 하네스: 진입점, 문서, 스크립트, smoke | DONE |
| O-01 | 기획·검수 | 오픈소스 선별 도입, Playwright Electron 확인, 프로젝트 스킬 | DONE |

## Sprint 1 — 실제 값이 화면까지

| ID | 우선 | 역할 | 작업 | 의존 | 검증 ID | 상태 |
|---|---|---|---|---|---|---|
| E-01 | P0 | 서버 | 통신 상태 판정(heartbeat, 연결) — 첫 EPICS 기술 검증 | 없음 | EPICS-06, STATE-08 | DONE |
| UI-01 | P0 | 화면·서버 | electron-vite + React + TS + Tailwind/shadcn 초기 구성, 보안 설정 | 없음 | ELEC-01, ELEC-02, ELEC-03 | TODO |
| BR-01 | P0 | 서버 | Bridge stdin 명령, Main의 Python 프로세스 관리, IPC | E-01, UI-01 | ELEC-04, ELEC-05, ELEC-06 | TODO |
| UI-02 | P1 | 화면 | 대상 목록, 상태 표시, 버튼 제어, 응답 시간 차트 | BR-01 | STATE-09 | TODO |

E-01과 UI-01은 파일이 겹치지 않아 병렬로 진행할 수 있다. 단, 둘 다 smoke_test.py를 고치므로
그 파일의 수정은 순서대로 한다.

## Sprint 2 — 저장과 마감

| ID | 우선 | 역할 | 작업 | 의존 | 검증 ID | 상태 |
|---|---|---|---|---|---|---|
| DB-01 | P0 | DB·서버 | SQLite 대상 CRUD, 실행 중 PV 추가·제거 | BR-01 | DATA-01 | TODO |
| DB-02 | P0 | DB·서버·화면 | 장애 이력, ACK (`INCIDENT`, `ACK` PV) | DB-01, UI-02 | 착수 시 정의 | TODO |
| QA-01 | P1 | 검수 | 시나리오 점검, Windows 패키징(Python 동봉), 문서 | DB-02 | 전체 | TODO |

## 작업 상세

### E-01 통신 상태 판정 (다음 작업)

- **질문**: TCP 연결은 살아 있는데 IOC가 값을 갱신하지 않는 상황을 실제 CA로 감지할 수 있는가?
- **범위**: `backend/pulseops/comm.py`(시계를 주입하는 순수 판정 로직), `subscriber.py`에 연결.
  통신 상태가 바뀌면 `{"type": "comm", "state": "CONNECTED|STALE|DISCONNECTED"}` 출력.
- **범위 밖**: Electron, 명령 입력, 화면.
- **시험 방법**: 실제 IOC 프로세스를 일시 정지(`tests/support/suspend.py`)해 TCP 연결은 유지한 채
  갱신만 멈춘다 (계획한 가짜 서버 대신 채택). IOC 종료·재시작은 기존 도우미를 쓴다.
- **완료 조건**
  1. heartbeat가 3초 이상 멈추면 5초 안에 STALE (연결은 유지)
  2. 갱신이 재개되면 CONNECTED
  3. IOC 종료 시 DISCONNECTED, 재시작 후 새 heartbeat를 받은 뒤에만 CONNECTED
  4. 통신 상태가 바뀌어도 서비스 `STATE` 값은 바꾸거나 지우지 않음
  5. 단위 테스트 + CA 통합 테스트, smoke의 EPICS-06·STATE-08을 실제 검사로 교체
  6. LEARNING.md에 판정 원리 추가

### UI-01 Electron 초기 구성

1. `npm run dev`가 기존 백엔드와 함께 Electron 창을 연다 (`dev.ps1` 갱신).
2. Renderer에서 `require`, `process`를 사용할 수 없음을 자동 테스트로 확인.
3. package.json에 `typecheck`, `lint`, `test`, `build`를 추가해 `verify`의 NOT_IMPLEMENTED 4개 해소.
4. CONVENTIONS.md의 ESLint 규칙 적용, `?.`를 넣으면 lint가 실패함을 확인.
5. 설치 전 Node 버전 확인. 전역 설치와 `nvm use` 금지.
6. `tests/e2e/probe-app` 검사를 실제 앱 검사(ELEC-01~03)로 옮기고 probe를 제거. `test`(Vitest) 스크립트는
   `tests/e2e`를 제외한다.
7. 설치할 electron 버전은 이미 고정한 45.5.0. electron-vite 호환을 설치 시 확인.

### UI-02 대시보드 (착수 시 확인할 조건)

- E2E-01~08을 `tests/e2e`에 구현 (E2E-09는 DB-02).
- 상태는 색+텍스트+아이콘, DOWN·통신 단절은 `role="alert"`, 그 외 전환은 polite, 샘플마다 알리지 않음.
- 키보드만으로 조작 가능, focus 대비 3:1, 본문 4.5:1.
- DEGRADED의 사유(느림 / 재시도 n/m) 표시 (D-17 확정 시 PV 추가).
- UI REVIEW에서 `pulseops-ui`, `pulseops-react` 기준 검수. Impeccable `detect` 도입 여부 재검토.

## 알려진 위험

| 위험 | 대응 시점 |
|---|---|
| 실행 중 PV 제거 시 기존 클라이언트에 끊김 통지가 없을 가능성 (추가만 검증됨) | DB-01 첫 단계에서 검증 |
| 점검이 thread pool을 공유해 느린 대상이 많으면 지연 | DB-01에서 대상 수 제한 검토 |
| PyInstaller에 caproto/numpy 포함 | QA-01 전에 조기 시험 |
| Playwright의 Electron 지원은 실험적 | Electron·Playwright 버전을 올릴 때 e2e 재확인 |
| 점검 실패 시 재시도 간격이 정상 주기와 같음 (Uptime Kuma는 별도 retry interval) | DB-01에서 대상 설정 항목 검토 |
| EPICS Base 도구와의 상호 운용 미검증 | 필요 시 EPICS Base 설치 승인 후 |
