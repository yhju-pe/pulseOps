# PV 명세

EPICS Channel Access. 접두사 기본값 `PULSE:`. 대상 PV는 `PULSE:<id>:<FIELD>`,
`<id>`는 `[A-Za-z0-9_-]{1,20}` (앱에서 추가한 대상은 재사용하지 않는 8자리 16진수).

## 시스템 PV

| PV | 타입 | 접근 | 의미 | 갱신 |
|---|---|---|---|---|
| `PULSE:SYS:HEARTBEAT` | LONG | R | IOC 생존 카운터 (1,000,000에서 0) | 1초마다 |
| `PULSE:SYS:TARGETS` | CHAR[4096] | R | 대상 id의 JSON 배열. 대상 발견용 | 시작, 대상 추가·수정·삭제 |

## 대상 PV

| 필드 | 타입 | 접근 | 의미 | 갱신 |
|---|---|---|---|---|
| `NAME` | CHAR[256] | R | 표시 이름 (UTF-8) | 시작, 수정 |
| `STATE` | ENUM | R | 0 UNKNOWN, 1 UP, 2 DEGRADED, 3 DOWN, 4 PAUSED | 샘플 |
| `LATENCY` | DOUBLE, ms | R | 마지막 성공 응답 시간 | 샘플 |
| `FAILS` | LONG | R | 연속 실패 횟수 | 샘플 |
| `MESSAGE` | CHAR[256] | R | `HTTP 200`, `timeout` 등 | 샘플 |
| `MAXFAILS` | LONG | R | DOWN 판정 실패 횟수 | 시작, 수정 |
| `INCIDENT` | ENUM | R | 0 NONE, 1 OPEN, 2 ACKED | 장애 변화 |
| `INCIDENTID` | LONG | R | 열린 장애의 id, 없으면 0 | 장애 변화 |
| `ENABLED` | ENUM | R/W | 0 Disabled, 1 Enabled. 일시중지/재개 | 쓰기 |
| `CHECK` | LONG | R/W | 0이 아닌 값을 쓰면 즉시 점검 | 쓰기 |
| `ACK` | LONG | R/W | `INCIDENTID`의 값을 쓰면 그 장애를 확인. 이미 닫혔거나 다른 id면 아무것도 하지 않음 | 쓰기 |

통신 상태(PROJECT.md)는 PV가 아니라 구독자가 만드는 값이다.

## 상태 전환 (`STATE`, `status.py`·`monitor.py`)

| 현재 | 사건 | 다음 |
|---|---|---|
| PAUSED 이외 | 성공, 응답 ≤ 지연 기준 | UP |
| PAUSED 이외 | 성공, 응답 > 지연 기준 | DEGRADED (`FAILS` = 0) |
| UNKNOWN/UP/DEGRADED | 실패, 연속 실패 < `MAXFAILS` | DEGRADED (`FAILS` > 0, 재시도) |
| PAUSED 이외 | 실패, 연속 실패 ≥ `MAXFAILS` | DOWN |
| DOWN (장애 진행) | 임계값 상향, IOC 재시작 후 실패 | DOWN 유지 (성공해야 벗어남) |
| 모든 상태 | `ENABLED` = 0 | PAUSED |
| PAUSED | `ENABLED` = 1 | UNKNOWN → 즉시 점검 |
| PAUSED 이외 | 대상 주소·포트·유형 변경 | UNKNOWN |

## 장애 전환 (`INCIDENT`)

| 현재 | 사건 | 다음 | 이력의 종료 구분 |
|---|---|---|---|
| NONE | DOWN 진입 | OPEN | — |
| OPEN | `ACK` | ACKED | (종료 아님) |
| OPEN/ACKED | 점검 **성공** | NONE | `recovered` |
| OPEN/ACKED | 일시중지 | NONE | `paused` |
| OPEN/ACKED | 주소 변경 | NONE | `reconfigured` |
| OPEN/ACKED | 대상 삭제 | PV 제거 | `deleted` |

IOC가 재시작되면 열린 장애를 DB에서 읽어 이어간다. 임계값 미만의 실패는 열린 장애를 닫지 않는다.

## 알람

| STATE | severity | status |
|---|---|---|
| UNKNOWN | INVALID | UDF |
| UP | NO_ALARM | NO_ALARM |
| DEGRADED | MINOR | STATE |
| DOWN | MAJOR | STATE |
| PAUSED | NO_ALARM | NO_ALARM |

`LATENCY`는 측정값이 있으면 STATE와 같은 알람이다. 없으면(실패, 일시중지, 재개 직후)
**숫자는 이전 값을 유지하고** severity `INVALID`, status `COMM`. `INVALID` 값은 차트에 그리지 않는다.

## 갱신 규칙

- **샘플**은 `LATENCY`, `FAILS`, `MESSAGE`, `STATE`이며 **같은 timestamp**다. `STATE`를 마지막에 쓴다.
  발생 시점: 점검 결과, 일시중지·재개, 주소 변경, 감시 시작.
- 값이 같아도 샘플마다 monitor 이벤트가 발생한다(caproto 동작). 일반 EPICS record는 보통 변화가 있을 때만 보낸다.
- 삭제한 대상의 PV는 서버에서 제거된다. 클라이언트는 `SYS:TARGETS`를 보고 구독을 해제해야 한다.
- 읽기 전용 PV에 쓰면 응답 없이 클라이언트가 타임아웃된다.

## 네트워크

`EPICS_CA_ADDR_LIST=127.0.0.1`, `EPICS_CA_AUTO_ADDR_LIST=NO`,
`EPICS_CAS_INTF_ADDR_LIST=127.0.0.1`, 포트 5064. 직접 지정한 환경 변수가 우선한다.
IOC는 포트가 이미 사용 중이면 시작하지 않는다.
