# 테스트 계획

## 수준

| 수준 | 위치 | 실행 |
|---|---|---|
| 하네스 일관성 | `scripts/check_harness.py` | verify |
| 린트·타입 | ruff, mypy | verify |
| 단위·통합 | `backend/tests/` | verify |
| 실제 동작 | `tests/smoke/smoke_test.py` | smoke |
| 프론트엔드 | Vitest(`src/**/*.test.ts`), 타입, 린트, 빌드 | verify |
| E2E | `tests/e2e/` (Playwright + Electron) | verify, `npm run test:e2e` |

모든 네트워크 대상은 `tests/support/target_server.py`의 로컬 서버다.

## 판정

- `PASS` 실제로 실행해 확인 / `FAIL` 실행했고 기준 미달
- `BLOCKED` 선행 조건 때문에 실행 불가 / `NOT_IMPLEMENTED` 기능이 아직 없음
- 구현하면 smoke의 `NOT_IMPLEMENTED` 항목을 실제 검사로 **교체**한다. 항목을 지우지 않는다.
- 최근 결과는 PROGRESS.md에만 기록한다.

## smoke 검증 항목

`check_harness.py`가 이 표와 smoke_test.py의 ID 목록이 같은지 검사한다.

### EPICS

| ID | 시나리오 | 성공 기준 |
|---|---|---|
| EPICS-01 | Soft IOC 실행 | 프로세스가 유지되고 CA 연결됨 |
| EPICS-02 | PV 생성·갱신 | 모든 대상의 PV 존재, timestamp가 증가 |
| EPICS-03 | 구독 이벤트 | polling 없이 heartbeat 변경 이벤트 3개 이상 수신 |
| EPICS-04 | 통신 종료 감지 | IOC 강제 종료 후 `disconnected` |
| EPICS-05 | 재연결·복구 | 재시작 후 재구독 없이, 재시작 시각 이후의 값 수신 |
| EPICS-06 | 오래된 데이터 구분 | heartbeat 정지 시 STALE |

### 상태

| ID | 시나리오 | 성공 기준 |
|---|---|---|
| STATE-01 | 정상 응답 | UP, `NO_ALARM` |
| STATE-02 | 응답 지연 | DEGRADED, `MINOR` |
| STATE-03 | HTTP 500 | DOWN, `MAJOR` |
| STATE-04 | TCP 연결 거부 | DOWN, `MAJOR` |
| STATE-05 | 타임아웃 | DOWN, 메시지 `timeout` |
| STATE-06 | HTTP·TCP 서버 중단·재시작 | DOWN 후 UP |
| STATE-07 | 일시중지·재개 | PV 쓰기로 PAUSED, 재개 후 UP |
| STATE-08 | 통신 장애의 UNKNOWN | 통신 상태 분리, 마지막 서비스 상태 유지 (E-01) |
| STATE-09 | 화면·알람·버튼 | PROJECT.md 버튼 규칙과 일치 (UI-02) |

타임아웃은 HTTP로만 재현한다. TCP connect 타임아웃은 로컬에서 안정적으로 만들 수 없다.

### Electron

| ID | 시나리오 | 성공 기준 | 작업 |
|---|---|---|---|
| ELEC-01 | 역할 분리 | main, preload, renderer 진입점 분리 | UI-01 |
| ELEC-02 | 보안 설정 | Context Isolation 켜짐, Node Integration 꺼짐 | UI-01 |
| ELEC-03 | IPC 노출 | `window.pulseops`의 허용 함수만 존재 | UI-01 |
| ELEC-04 | 입력 검증 | 잘못된 IPC 입력 거부 | BR-01 |
| ELEC-05 | 프로세스 수명 | 앱 종료 후 Python 프로세스 없음 | BR-01 |
| ELEC-06 | 누수 | 재구독·재로딩 후 구독·리스너 수가 늘지 않음 | BR-01 |

### 데이터

| ID | 시나리오 | 성공 기준 |
|---|---|---|
| DATA-01 | 저장 유지 | 대상과 장애 이력이 재실행 후 유지 (DB-01) |

## E2E 시나리오 (Playwright)

실제 빌드된 앱, 실제 Python 두 프로세스, 실제 CA, 로컬 대상 서버를 사용한다(`tests/e2e/fixture.ts`).
장애는 프로세스를 종료하거나 일시 정지해 만든다. spec의 **테스트 제목**에 ID가 있어야 구현으로 인정한다.

| ID | 시나리오 | 성공 기준 | 파일 |
|---|---|---|---|
| E2E-01 | 화면에서 대상 등록, 정상 응답 | 입력 검증, "정상", 차트 점 증가 | `monitoring` |
| E2E-02 | 응답 지연과 재시도 | "응답 지연"과 "재시도 중 n/m" 구분 | `monitoring` |
| E2E-03 | HTTP 500, TCP 거부 | "장애", `role="alert"`, 측정 없음은 빈칸 | `monitoring` |
| E2E-04 | IOC 종료 | 전 대상 "통신 끊김", 명령 비활성·거부 | `resilience` |
| E2E-05 | IOC 일시 정지 | "데이터 정체", 과거 값·수신 시각 유지, 버튼 비활성 | `resilience` |
| E2E-06 | IOC·Bridge·대상 서버 재시작 | **새 샘플** 수신으로 자동 복구 | `resilience` |
| E2E-07 | 상태별 화면 | 상태마다 다른 글자와 아이콘 | `monitoring` |
| E2E-08 | 버튼, 즉시 점검 | PROJECT.md 버튼 규칙 | `monitoring` |
| E2E-09 | 발생·ACK·복구·중지 종료·재실행 | 이력 구분, 알림, 재실행 후 유지, 수정·삭제 | `history` |

`security.spec.ts`, `process.spec.ts`는 ELEC-01~06이다. `electron-probe.spec.ts`는 보안 검사가 실패할 수
있음을 보이는 음성 대조군이다.

환경 제약: Playwright의 Electron 지원은 실험적이다. 창을 숨긴 채 실행한다(`PULSEOPS_HIDDEN`).
OS 알림창 자체는 확인하지 않고 `Notification.show` 호출을 대체해 확인한다. 화면 이미지 비교와
화면 낭독기 시험은 하지 않는다. CI 환경은 없다.

## pytest 범위

상태 전이(`test_status.py`), 점검(`test_probes.py`), 통신 판정(`test_comm.py`), DB·검증(`test_db.py`),
샘플 조립(`test_samples.py`), CA 종단·정지 감지·구독 정리(`test_ca_integration.py`),
앱의 두 프로세스·장애 이력(`test_app_processes.py`), 실행 중 PV 추가(`test_dynamic_pv.py`).
