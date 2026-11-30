# 아키텍처

## 구조

```mermaid
flowchart LR
  subgraph Electron
    R[Renderer<br/>React + Zustand] <-->|contextBridge| P[Preload]
    P <-->|IPC| M[Main process]
  end
  subgraph IOC[Python: IOC 프로세스]
    C[수집기<br/>대상별 asyncio task] --> PV[Soft IOC<br/>PV]
    C --> DB[(SQLite)]
  end
  subgraph Bridge[Python: Bridge 프로세스]
    S[CA client]
  end
  T[HTTP / TCP 대상]
  C -->|requests / socket| T
  PV -->|CA monitor| S
  S -->|CA put| PV
  S -->|stdout JSON| M
  M -->|stdin JSON: 제어| S
  M <-->|stdio JSON: 설정, 이력| IOC
```

| 구성 | 상태 |
|---|---|
| 수집기, Soft IOC | 구현 |
| 구독자 (Bridge의 stdout 방향) | 구현 |
| 통신 상태 판정, Bridge stdin | 예정 (E-01, BR-01) |
| Electron (Main, Preload, Renderer) | 예정 (UI-01, UI-02) |
| SQLite, IOC stdio | 예정 (DB-01) |

## 책임

| 프로세스 | 책임 | 하지 않는 것 |
|---|---|---|
| IOC | 점검, 서비스 상태 판정, PV 발행, SQLite | 화면 로직 |
| Bridge | CA 구독/쓰기, 통신 상태 판정, JSON 변환 | 서비스 상태 판정, DB |
| Main | Python 프로세스 실행·재시작·종료, IPC 중계, 입력 검증 | EPICS 프로토콜 |
| Preload | 허용한 함수만 `window.pulseops`로 노출 | 임의 채널 전달 |
| Renderer | 표시, 버튼 제어, 차트 | Node API 사용 |

## 모듈

| 경로 | 역할 |
|---|---|
| `backend/pulseops/config.py` | `Target` 정의와 검증 |
| `backend/pulseops/probes.py` | HTTP/TCP 점검 → `CheckResult` |
| `backend/pulseops/status.py` | 순수 상태 머신 |
| `backend/pulseops/pvs.py` | PV 이름, 읽기 전용/명령 채널 타입 |
| `backend/pulseops/ioc.py` | 점검 루프와 CA 서버 |
| `backend/pulseops/subscriber.py` | CA 구독 → JSON 줄 출력 |
| `backend/pulseops/comm.py` | 통신 상태 판정 (CONNECTED / STALE / DISCONNECTED) |
| `backend/pulseops/ca_env.py` | loopback 전용 CA 설정 |
| `backend/tests/` | pytest |
| `tests/support/` | 로컬 테스트 대상 서버, IOC 실행 도우미 |
| `tests/smoke/` | 실제 프로세스·CA 검증 |
| `tests/e2e/` | Playwright. 현재는 Electron 자동화 확인용 probe 앱 |
| `scripts/` | 설치, 검사, 실행, 검증 |
| `src/{main,preload,renderer,shared}/` | 예정. `shared`는 IPC 메시지 타입 |

## 데이터 흐름

**실시간 값 (IOC → 화면)**

1. 대상별 task가 `asyncio.to_thread`로 점검한다.
2. `StatusEvaluator`가 결과를 서비스 상태로 바꾼다.
3. 같은 timestamp로 `LATENCY → FAILS → MESSAGE → STATE` 순서로 쓴다.
4. CA monitor가 Bridge에 전달되고, Bridge는 한 줄에 JSON 하나를 출력한다.
5. Main이 줄 단위로 파싱해 `webContents.send`로 보내고 Zustand store가 갱신된다.

**명령 (화면 → IOC)**: Renderer → IPC → Main → Bridge stdin → CA put → IOC.
화면은 낙관적으로 바꾸지 않고, IOC가 발행한 새 값을 받아서 바꾼다.

**설정·이력**: Main → IOC stdin(요청 id 포함) → SQLite → IOC stdout 응답.
IOC 로그는 stderr로 보내 stdout 메시지와 섞지 않는다.

### stdout 메시지 (현재 구현)

```json
{"type": "connection", "pv": "PULSE:web:STATE", "state": "connected"}
{"type": "value", "pv": "PULSE:web:STATE", "value": "UP", "severity": "NO_ALARM", "timestamp": 1796041363.25}
```

## 장애 처리

| 장애 | 감지 | 대응 |
|---|---|---|
| 대상 서버 장애 | 점검 실패 누적 | 서비스 상태 DEGRADED → DOWN |
| IOC 종료·단절 | CA 연결 콜백 `disconnected` | 통신 상태 DISCONNECTED. caproto가 재검색·재구독 |
| 연결된 채 IOC 정지 | `SYS:HEARTBEAT` 정지 | 통신 상태 STALE (E-01) |
| IOC/Bridge 프로세스 종료 | Main의 child `exit` | 지연을 늘려 가며 재실행 (BR-01) |

## Electron 보안 기준

`nodeIntegration: false`, `contextIsolation: true`, `sandbox: true`, CSP 적용.
Preload는 `ipcRenderer`를 그대로 노출하지 않는다. Main은 Renderer 입력을 다시 검증한다.
이벤트 구독 함수는 해제 함수를 반환해 리스너 누수를 막는다.
