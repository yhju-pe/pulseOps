# 진행 상황

최종 갱신: 2026-12-01

## 현재 상태

- **MVP 완료**: P-01, H-01, O-01, E-01, UI-01, BR-01, DB-01, UI-02, DB-02, QA-01.
- 다음 후보: QA-02 설치 패키징(D-26, 승인 필요). 그 밖의 후보는 SPRINT.md.
- 브랜치: `develop`에서 작업하고 검증 후 `master`에 반영한다.

## 최근 검증 (Windows 11)

| 명령 | 결과 | 종료 코드 |
|---|---|---|
| `npm run verify` | PASS 9: 하네스, ruff, mypy, pytest 72, 타입, ESLint, Vitest 50, 빌드, Playwright 24 | 0 |
| `npm run smoke` | PASS 22, FAIL 0 | 0 |
| 새 clone에서 `bootstrap` → `doctor` → `verify` → `smoke` | 성공 (패키지 캐시가 있는 상태) | 0 |
| `npm run dev`, `npm run dev -- -NoUi` | 테스트 대상 표시, CA 구독 출력 확인 | 0 |
| 빌드한 앱 실행 | 외부 HTTPS 예제 대상 정상, 닫힌 로컬 포트 장애, 잔존 프로세스 없음 | 0 |

커밋 이력은 작업 단위로 다시 나눠 정리했다. 각 작업의 마지막 상태는 검증한 내용과 같지만, 작업
중간의 커밋은 따로 검증하지 않았다.

## 독립 검수 (`reviewer` 에이전트)

BR-01·DB-01·UI-02·DB-02를 읽기 전용으로 1회 검수했고 지적 8건을 반영했다.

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

## 검증 환경

| 항목 | 값 |
|---|---|
| Node.js / Python | 22.22.3 / 3.13.1 |
| Electron 내장 | Electron 45.5.0, **Chromium 156.0.8078.109**, Node 24.22.3 |
| EPICS | caproto 1.3.0 (EPICS Base 미사용) |

## 알아둘 것

- E2E는 실제 프로세스를 종료·정지한다. 중간에 강제로 끊으면 `pulseops` Python이나 Electron이 남았는지 확인한다.
- smoke의 caproto 클라이언트 로그는 `.logs\smoke-caproto.log`.
- 읽기 전용 PV 쓰기는 응답 없이 타임아웃된다.
- Playwright는 `cmd.exe`를 거쳐 Electron을 띄운다. `app.process().pid`는 앱의 PID가 아니다.
