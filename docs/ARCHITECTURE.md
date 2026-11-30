# 아키텍처

## 구조

```mermaid
flowchart LR
  subgraph Electron
    R[Renderer<br/>React + Zustand] <-->|contextBridge| P[Preload]
    P <-->|IPC| M[Main process]
  end
  subgraph IOC[Python: IOC 프로세스]
    C[TargetMonitor<br/>대상별 asyncio task] --> PV[Soft IOC<br/>PV]
    C --> DB[(SQLite)]
  end
  subgraph Bridge[Python: Bridge 프로세스]
    S[CA client + CommMonitor]
  end
  T[HTTP / TCP 대상]
  C -->|requests / socket| T
  PV -->|CA monitor| S
  S -->|CA put| PV
  S -->|stdout JSON: 값, 통신 상태| M
  M -->|stdin JSON: 명령| S
  M <-->|stdio JSON: 대상 설정, 이력, 장애 이벤트| IOC
```

## 책임

| 프로세스 | 책임 | 하지 않는 것 |
|---|---|---|
| IOC | 점검, 서비스 상태·장애 판정, PV 발행, SQLite | 화면 로직 |
| Bridge | CA 구독·쓰기, 통신 상태 판정, 샘플 조립 | 서비스 상태 판정, DB |
| Main | Python 실행·재시작·종료, IPC 검증·중계, 상태 보관, 알림 | EPICS 프로토콜 |
| Preload | 함수 7개를 `window.pulseops`로 노출 | `ipcRenderer` 노출 |
| Renderer | 표시, 버튼 제어, 차트, 접근성 알림 | Node API 사용 |

## 모듈

| 경로 | 역할 |
|---|---|
| `backend/pulseops/config.py` | `Target` 정의와 검증(최종 기준) |
| `backend/pulseops/probes.py` | HTTP/TCP 점검 |
| `backend/pulseops/status.py` | 순수 상태 머신 |
| `backend/pulseops/monitor.py` | 대상 하나의 PV, 점검 루프, 명령, 장애 |
| `backend/pulseops/ioc.py` | CA 서버, 대상 추가·삭제, stdio 요청 |
| `backend/pulseops/db.py` | SQLite: 대상, 장애 이력 |
| `backend/pulseops/subscriber.py` | CA 구독·쓰기, 대상 발견 |
| `backend/pulseops/comm.py` | CONNECTED / STALE / DISCONNECTED 판정 |
| `backend/pulseops/samples.py` | PV 4개를 샘플 하나로 조립 |
| `backend/pulseops/bridge.py` | 앱용 CA 클라이언트 프로세스 |
| `backend/pulseops/{pvs,stdio,ca_env}.py` | PV 타입, JSON 줄 통신, CA 네트워크 설정 |
| `src/shared/` | 타입, 상태 reducer, 표시·버튼 규칙, 입력 검증, 알림 문구 (순수 함수) |
| `src/main/` | `child.ts` 프로세스 관리, `backend.ts` 조립, `ipc.ts`, `security.ts`, `notify.ts` |
| `src/preload/` | 노출 API |
| `src/renderer/` | `store.ts`, 컴포넌트, 디자인 토큰(`styles.css`) |
| `backend/tests/`, `src/**/*.test.ts` | 단위·통합 |
| `tests/support/`, `tests/smoke/`, `tests/e2e/` | 테스트 대상 서버, smoke, Playwright |

## 데이터 흐름

**실시간 값 (IOC → 화면)**

1. `TargetMonitor.run`이 `run_check`를 worker thread에서 실행한다.
2. `StatusEvaluator.apply`가 서비스 상태를 정하고, 장애를 열거나 닫는다.
3. 같은 timestamp로 `LATENCY → FAILS → MESSAGE → STATE`를 쓴다.
4. Bridge의 CA monitor 콜백 → `SampleAssembler`가 샘플 하나로 조립 → stdout 한 줄.
5. Main `Backend.handleBridge`가 수신 시각을 붙이고 `reduce`로 상태를 갱신한 뒤 `webContents.send`.
6. Renderer store가 같은 `reduce`를 적용하고, 컴포넌트는 `deriveView`로 표시 상태를 계산한다.

**명령 (화면 → IOC)**: `sendCommand` → Main 검증 → Bridge stdin → CA put(`ENABLED`/`CHECK`/`ACK`) → IOC.
화면은 낙관적으로 바꾸지 않고 IOC가 발행한 새 값을 받아서 바꾼다.

**설정·이력**: Renderer → Main → IOC stdin → SQLite → 응답. 대상 목록이 바뀌면 IOC가
`SYS:TARGETS` PV(Bridge용)와 `targets` 메시지(Main용)를 함께 내보낸다.

**새로고침**: Main이 상태를 보관하므로 Renderer는 이벤트를 구독한 뒤 snapshot을 받아 복원한다.

## 프로세스 통신 형식 (한 줄에 JSON 하나)

| 방향 | 메시지 |
|---|---|
| Main → IOC | `{"id", "method": "targets.list｜add｜update｜remove" 또는 "incidents.list", "params"}` |
| IOC → Main | `ready`, `targets`, `incident`(opened/recovered/…), `response`, `fatal` |
| Main → Bridge | `{"id", "targetId", "command": "pause｜resume｜check｜ack"}` |
| Bridge → Main | `comm`, `sample`, `incidentState`, `response` |

Python의 stdout은 프로토콜 전용이며(`stdio.claim_stdout`) 로그는 stderr로 나가 Main이 파일에 쓴다.

## 장애 처리

| 장애 | 감지 | 대응 |
|---|---|---|
| 대상 서버 장애 | 점검 실패 누적 | DEGRADED(재시도) → DOWN, 장애 기록, 알림 |
| IOC 종료·단절 | CA 연결 콜백 | DISCONNECTED. caproto가 재검색·재구독 |
| IOC 정지(연결 유지) | heartbeat 값이 3초 넘게 불변 | STALE |
| 대상 하나의 점검만 멈춤 | 주기 + 타임아웃 + 5초 동안 새 샘플 없음 | 그 대상만 "데이터 정체" |
| IOC/Bridge 프로세스 종료 | child `exit` | 1초부터 두 배씩(최대 30초) 재실행 |
| 앱 강제 종료 | Python의 stdin EOF | 스스로 종료 |
| 포트 충돌 | IOC 시작 전 bind 확인 | `fatal` 메시지, 화면에 표시 |

## Electron 보안

`nodeIntegration: false`, `contextIsolation: true`, `sandbox: true`, CSP(빌드는 inline script 금지),
새 창·외부 이동·권한 요청 거부, 단일 인스턴스. IPC 핸들러는 보낸 frame을 확인하고 입력을 검증한다.
