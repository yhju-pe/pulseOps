# PV 명세

EPICS Channel Access. 접두사 기본값 `PULSE:`. 대상 PV는 `PULSE:<id>:<FIELD>`,
`<id>`는 `[A-Za-z0-9_-]{1,20}`.

## 시스템 PV (구현)

| PV | 타입 | 접근 | 의미 | 갱신 |
|---|---|---|---|---|
| `PULSE:SYS:HEARTBEAT` | LONG | R | IOC 생존 카운터 (1,000,000에서 0) | 1초마다 |
| `PULSE:SYS:TARGETS` | CHAR[4096] | R | 대상 id의 JSON 배열. 대상 발견용 | 시작 시 |

## 대상 PV (구현)

| 필드 | 타입 | 접근 | 의미 | 갱신 |
|---|---|---|---|---|
| `NAME` | CHAR[256] | R | 표시 이름 (UTF-8) | 시작 시 |
| `STATE` | ENUM | R | 0 UNKNOWN, 1 UP, 2 DEGRADED, 3 DOWN, 4 PAUSED | 점검·일시중지·재개 |
| `LATENCY` | DOUBLE, ms | R | 마지막 성공 응답 시간 | 〃 |
| `FAILS` | LONG | R | 연속 실패 횟수 | 〃 |
| `MESSAGE` | CHAR[256] | R | `HTTP 200`, `timeout` 등 | 〃 |
| `ENABLED` | ENUM | R/W | 0 Disabled, 1 Enabled. 일시중지/재개 명령 | 쓰기 시 |

## 대상 PV (예정: DB-02)

| 필드 | 타입 | 접근 | 의미 |
|---|---|---|---|
| `INCIDENT` | ENUM | R | NONE, OPEN, ACKED |
| `ACK` | LONG | R/W | 1을 쓰면 열린 장애 확인 |

통신 상태(PROJECT.md)는 PV가 아니라 구독자가 만드는 값이다.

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

- 점검 한 번의 `LATENCY`, `FAILS`, `MESSAGE`, `STATE`는 **같은 timestamp**다. 샘플을 묶는 키다.
- `STATE`를 마지막에 쓴다.
- 값이 같아도 점검마다 monitor 이벤트가 발생한다(caproto 동작). 일반 EPICS record는 보통 변화가 있을 때만 보낸다.
- `NAME`, `ENABLED`는 구독 시점과 변경 시에만 도착한다.

## 네트워크

`EPICS_CA_ADDR_LIST=127.0.0.1`, `EPICS_CA_AUTO_ADDR_LIST=NO`,
`EPICS_CAS_INTF_ADDR_LIST=127.0.0.1`, 포트 5064. 직접 지정한 환경 변수가 우선한다.
