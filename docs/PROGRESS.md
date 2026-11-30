# 진행 상황

최종 갱신: 2026-12-01

## 현재 상태

- **MVP 완료**: Sprint 0~3의 P-01, H-01, O-01, E-01, UI-01, BR-01, DB-01, UI-02, DB-02, QA-01.
- 남은 승인 대상: QA-02 설치 패키징(D-26).
- Git: 작업 위치 `C:\codeing\workSpace\pulseOps`, 브랜치 `develop`(기준 `master`). 원격 없음, push·배포 없음.
- 2026-12-01 이력 정리: 단계별 커밋 5개를 작업 단위 26개로 나눴다. 각 단계 마지막 커밋의 파일 트리는
  원본과 동일하다. 단계 중간의 커밋은 따로 검증하지 않았다. 원본 이력은 `backup/pre-cleanup`에 있다.

## 최근 검증 (2026-11-30, 이 PC)

| 명령 | 결과 | 종료 코드 |
|---|---|---|
| `npm run verify` | PASS 9: 하네스, ruff, mypy, pytest 72, 타입, ESLint, Vitest 50, 빌드, Playwright 24 | 0 |
| `npm run smoke` | PASS 22, FAIL 0 | 0 |
| 새 clone: `bootstrap` → `doctor` → `verify` → `smoke` | 모두 성공 (doctor PASS 33, WARN 1) | 0 |
| `npm run dev` (50초) | 시드 대상 4개 표시, 콘솔 오류·잔존 프로세스 없음 | 0 |
| `npm run dev -- -NoUi` | CA 구독 출력 확인 | 0 |
| `npm start`에 해당하는 빌드 앱 실행 | `https://example.com` 정상, 닫힌 로컬 포트 장애, 잔존 프로세스 없음 | 0 |

새 clone 검증은 기능 완료 커밋 `3e4d73e` 시점(당시 `1ac2b62`)이며 npm·pip·Electron의 로컬 캐시가 있는 상태다.
doctor의 WARN은 사용자 `.npmrc`의 Python 2.7 설정(변경하지 않음)이다.

## 독립 검수 (`reviewer` 에이전트, 2026-11-30)

BR-01·DB-01·UI-02·DB-02를 읽기 전용으로 1회 검수. 지적 8건 모두 반영했다.

| 지적 | 조치 | 확인 |
|---|---|---|
| 장애가 열린 채 점검 전·재시도 표시, ACK 활성 | 성공 전까지 DOWN, ACK는 장애 표시에서만 | pytest, Vitest |
| 종료한 child의 남은 출력 처리 | 현재 child의 출력만 처리 | 코드 변경. 경합 재현 테스트는 없음 |
| 실패한 명령이 늦게 적용, ACK가 새 장애에 적용 | 결과 불명 문구, `INCIDENTID` | ACK는 pytest. 늦은 put은 위험으로 기록 |
| 반복 경고 미알림 | 노드 교체 | E2E |
| 복구 테스트가 새 데이터를 확인하지 않음 | 수신 시각 변화 확인 | E2E |
| 설정 저장과 장애 종료의 비원자성 | 순서 변경, 시작 시 정리 | pytest |
| 삭제 대상의 명령 PV 캐시 | 함께 제거 | pytest |
| IPC 거부 주체 미구분 | 오류 문구로 확인 | E2E |

검수 수정 이후의 코드는 다시 검수받지 않았고 위 검증으로만 확인했다.

## 미검증

설치 패키징, 다른 PC·다른 Windows 버전, 대상 다수의 부하·장시간 실행, EPICS Base 도구 상호 운용,
화면 낭독기와 대비 측정, OS 알림창의 실제 표시, 시스템 시각 변경, 절전 복귀.
위험 목록은 SPRINT.md.

## 환경

| 항목 | 값 |
|---|---|
| OS / Shell | Windows 11, Windows PowerShell 5.1 (코드페이지 949) |
| PC의 Node / npm | 22.22.3 / 10.9.8. nvm-windows의 다른 버전은 전환하지 않음 |
| Electron 내장 | Electron 45.5.0, **Chromium 156.0.8078.109**, Node 24.22.3 |
| Python | 3.13.1 (`backend\.venv`) |
| EPICS | caproto 1.3.0. EPICS Base 없음 |

## 알아둘 것 (다음 작업자)

- E2E는 실제 프로세스를 종료·정지한다. 중간에 강제로 끊으면 `pulseops` Python이나 Electron이 남았는지 확인한다.
- smoke의 caproto 클라이언트 로그는 `.logs\smoke-caproto.log`.
- 읽기 전용 PV 쓰기는 응답 없이 타임아웃된다.
- Playwright는 `cmd.exe`를 거쳐 Electron을 띄운다. `app.process().pid`는 앱의 PID가 아니다.

## 작업 기록

| 작업 | 커밋 범위 | 핵심 |
|---|---|---|
| P-01, H-01, O-01 | `da62609`..`2e4fe03` | PoC, 하네스, 오픈소스 |
| E-01 | `f5e13fc`..`672a2d4` | heartbeat 변화로 STALE 판정, 실제 프로세스 정지로 검증 |
| UI-01 | `3a8aaf6`..`20b8fd2` | 격리된 Renderer, lint 규칙 |
| BR-01, DB-01, UI-02, DB-02 | `f495edd`..`3e4d73e` | 두 Python 프로세스, SQLite, 동적 PV, 대시보드, 이력 |
| QA-01 | `9fa8ddb`..`b479354` | 재현 확인, 문서 |
