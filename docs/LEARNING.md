# 학습 노트

구조는 [ARCHITECTURE.md](ARCHITECTURE.md), PV·상태 전환은 [PV-SPEC.md](PV-SPEC.md), 선택 이유는
[DECISIONS.md](DECISIONS.md). 여기서는 **왜 → 어떤 문제 → 어떤 코드** 순서로 설명한다.
코드 조각은 핵심만 줄인 것이다.

## 1. EPICS와 Soft IOC

**왜**: 값을 만드는 쪽과 보는 쪽을 분리하는 제어 시스템 표준이다. 값마다 timestamp와 알람이 함께 간다.

- **PV**: 이름으로 접근하는 값. **IOC**: PV를 제공하는 서버. 장비 없이 소프트웨어만 있으면 Soft IOC.
- **Channel Access**: 클라이언트가 UDP로 PV 이름을 검색하고, 응답한 서버와 TCP로 통신한다.

`backend/pulseops/ioc.py` — caproto 서버는 이름 → 채널 객체의 dict를 그대로 PV 데이터베이스로 쓴다.

```python
self.pvdb = {system_pv(prefix, "HEARTBEAT"): self.heartbeat, ...}
Context(self.pvdb).run(startup_hook=started)      # 서버 + 우리 task들
self.pvdb.update(monitor.pvdb)                    # 실행 중 대상 추가
```

전통적인 IOC는 record 목록이 고정이다. caproto는 검색할 때마다 dict를 조회하므로 실행 중 추가가
가능하다는 것을 `backend/tests/test_dynamic_pv.py`로 먼저 확인하고 설계에 사용했다.

## 2. PV 발행과 구독

`backend/pulseops/monitor.py` — 발행:

```python
await publish(self.latency, latency_ms, timestamp, alarm)
await publish(self.failures, ..., timestamp)
await publish(self.message_pv, ..., timestamp)
await publish(self.state, status.name, timestamp, alarm)   # 마지막
```

`backend/pulseops/subscriber.py` — 구독:

```python
subscription = pv.subscribe(data_type="time")   # 값 + timestamp + severity
subscription.add_callback(callback)
self._callbacks.append(callback)                 # caproto는 약한 참조만 보관
```

마지막 줄이 없으면 **오류 없이** 이벤트가 끊긴다.

PV 네 개는 따로 도착하므로 `samples.py`가 **같은 timestamp**끼리 모은다. 더 오래된 timestamp의 조각은
버린다. 화면이 "UP인데 실패 3회" 같은 섞인 상태를 보지 않게 하는 장치다.

대상 발견: `SYS:TARGETS`를 구독하다가 목록이 바뀌면 새 PV를 구독하고, 삭제된 대상은
`_follow_targets`에서 구독·콜백·캐시를 제거한다.

## 3. Polling과 Subscription

| | Polling | Subscription (monitor) |
|---|---|---|
| 누가 시작 | 보는 쪽이 주기적으로 요청 | 값을 가진 쪽이 갱신 시 전송 |
| 이 프로젝트 | 수집기 → 대상 서버 | Bridge ← IOC, 화면 ← Main |
| 약점 | 주기만큼 늦고 요청 낭비 | 침묵이 "변화 없음"인지 "고장"인지 모름 |

약점 때문에 heartbeat(7절)가 필요하다.

## 4. Python 수집기와 CA client

- **수집기**(`probes.py`, `monitor.py`): HTTP는 `stream=True`로 응답 헤더까지의 시간을 `perf_counter`로
  잰다(DNS·TCP·TLS 포함). TCP는 handshake 시간이다. `requests`의 timeout은 전체 시간이 아니라 연결과
  각 수신 대기의 제한이다. 프록시 환경 변수는 무시한다.
- **동시성**: CA 서버와 점검 루프가 asyncio loop 하나에서 돈다. blocking 점검은 thread pool에서
  실행한다. loop에서 직접 부르면 타임아웃 동안 PV 응답이 멈춘다.
- **CA client**(`bridge.py`): CA 이벤트를 JSON 한 줄로, 명령을 CA put으로 바꾼다. put이 타임아웃되면
  적용 여부를 알 수 없다고 알린다.
- **stdio**(`stdio.py`): stdout을 복제해 프로토콜 전용으로 쓰고 fd 1은 stderr로 돌린다. 라이브러리의
  출력이 JSON 스트림을 깨지 못한다. stdin이 닫히면(부모 종료) 스스로 끝난다.

## 5. Electron: Main, Preload, Renderer

| 프로세스 | 권한 | 파일 |
|---|---|---|
| Main | Node·OS | `src/main/index.ts`, `backend.ts`, `child.ts` |
| Preload | 제한된 Electron API | `src/preload/index.ts` |
| Renderer | 웹 페이지 수준 | `src/renderer/` |

**왜**: 웹 기술로 화면을 만들되 OS 권한은 Main에만 둔다. Python 프로세스를 앱 수명에 묶는다.

`child.ts`는 Python 하나를 관리한다: 줄 단위 파싱, 요청 id로 응답 짝짓기, 종료 시 대기 요청 실패 처리,
1·2·4…초 간격 재시작, 종료할 때 stdin을 닫고 3초 뒤 강제 종료. 종료한 child의 남은 출력은 버린다.

`index.ts`의 `before-quit`은 Python이 끝날 때까지 앱 종료를 미룬다.

## 6. IPC와 보안

```ts
// preload: 채널 이름과 ipcRenderer는 밖에 주지 않는다
sendCommand: (targetId, command) => ipcRenderer.invoke(CHANNELS.command, targetId, command)
onEvent: (listener) => { ipcRenderer.on(...); return () => ipcRenderer.removeListener(...) }

// main/ipc.ts: 보낸 frame 확인 → 인자 검증 → Python
isTargetId(targetId) && isCommand(command) ? backend.command(targetId, command) : rejected
```

- Context Isolation: preload와 페이지의 JavaScript 환경 분리. Node Integration off: 페이지에 `require` 없음.
- CSP, 새 창·외부 이동·권한 거부. 주입된 스크립트가 OS나 외부에 닿기 어렵게 한다.
- 검증은 Main(`shared/validate.ts`)과 IOC(`config.py`) 두 번. 데이터 소유자가 최종 기준이다.
- 보안 검사가 실패할 수 있음을 보이려고, 격리를 끈 창에서 `require`가 보이는지 확인한다
  (`tests/e2e/electron-probe.spec.ts`, 음성 대조군).

## 7. STALE과 통신 장애 감지

**문제**: TCP 연결이 살아 있으면 CA는 아무것도 알리지 않는다. IOC가 멈추면 옛 값이 정상처럼 보인다.

`backend/pulseops/comm.py`:

```python
def heartbeat(self, value):
    if self._value is not None and value != self._value:
        self._changed_at = self._clock()      # "바뀐" 시각만 생존 증거
    self._value = value
```

- 첫 수신값은 증거가 아니다. 정지한 IOC도 새 구독에는 마지막 값을 보낸다.
- 구독자의 `monotonic` 시계를 써 IOC 시계나 시스템 시각 변경에 영향받지 않는다.
- "안 옴"은 콜백이 없으므로 timer(0.25초)가 평가한다. 연결 콜백이 끊김을 알리면 즉시 DISCONNECTED.
- IOC는 살아 있는데 대상 하나만 멈추면 `src/shared/view.ts`가 수신 시각으로 그 대상만 정체 처리한다.
- 화면은 마지막 값과 수신 시각을 남기고 "과거 값"으로 표시하며 명령을 비활성화한다.
- 검증: `tests/support/suspend.py`로 실제 IOC를 얼린다(E2E-05, smoke EPICS-06).

## 8. 상태 전환과 예외 처리

`status.py`는 네트워크·EPICS·시계가 없는 순수 상태 머신이라 단위 테스트가 쉽다.

```python
down = self.outage or self.failures >= self.failure_threshold
self.status = Status.DOWN if down else Status.DEGRADED
```

경합과 예외(`monitor.py`):

| 상황 | 처리 |
|---|---|
| 점검 중 일시중지·주소 변경 | `generation`이 달라진 늦은 결과는 버림 |
| PV 여러 개를 쓰는 중 명령 | 대상별 `lock` |
| 장애 중 재시작·임계값 상향 | `restore_outage` / `outage`: 성공 전까지 DOWN |
| 장애 중 일시중지 | 이력에 `paused`. 복구가 아님 |
| 늦게 도착한 ACK | `INCIDENTID`가 다르면 무시 |
| 점검 루프 밖의 예상 못한 예외 | IOC가 종료되어 Main이 재시작 (정상처럼 보이는 죽은 IOC 방지) |

## 9. 실시간 값과 React 갱신

- `store.ts`: IPC 구독은 React 밖에서 **한 번**. 컴포넌트가 다시 마운트돼도 늘지 않는다.
- snapshot 복원: IPC는 순서가 보장되므로 "구독 후 snapshot 적용"이면 빠지는 이벤트가 없다.
- `src/shared/state.ts` reducer: 같은 timestamp 샘플은 무시(재연결 때의 현재값 재전송), 통신이 끊기면
  차트에 빈 점을 넣고 값은 보존, 이력은 150개.
- `useTargetView`: 행마다 자기 대상만 selector로 구독. 표시 상태는 저장하지 않고 렌더 중 계산.
- 1초 tick은 "침묵"을 알아채기 위한 것이다. 차트는 `memo`라 새 점이 있을 때만 다시 그린다.
- `Announcer`: 상태가 **바뀔 때만** 알림. 장애·단절은 `role="alert"`.

## 10. SQLite 저장 구조 (`db.py`)

| 테이블 | 주요 열 |
|---|---|
| `targets` | 설정 전체, `enabled`(일시중지 유지) |
| `incidents` | `opened_at`, `acked_at`, `closed_at`, `close_reason`, 대상 이름 사본 |

```sql
CREATE UNIQUE INDEX one_open_incident ON incidents (target_id) WHERE closed_at IS NULL;
```

- 대상당 열린 장애 하나를 **DB가** 보장한다. `INSERT OR IGNORE`로 중복 생성을 막는다.
- ACK와 종료는 다른 열이라 "확인했지만 진행 중", "확인 없이 복구"를 모두 표현한다.
- 이력은 대상 삭제 후에도 남아야 하므로 외래 키가 없고 이름을 복사해 둔다.
- 여는 프로세스는 IOC 하나다. 값은 항상 `?` 바인딩으로 전달한다.

## 11. 겪은 문제 (라이브러리·환경)

| 증상 | 원인 | 해결 |
|---|---|---|
| 한글 `NAME` 미수신 | numpy 없이는 caproto CHAR가 signed | numpy 추가 |
| 실패한 `LATENCY`가 `NO_ALARM` | 숫자형 한계값 검사가 알람 초기화 | `verify_value=False` |
| 긴 문자열 잘림 | `DBR_STRING`은 40바이트 | CHAR waveform에 UTF-8 |
| 읽기 전용 PV 쓰기가 타임아웃 | caproto가 거부 응답을 주지 않음 | 접근 권한·타임아웃 고려 |
| TCP 거부가 `timeout`으로 보임 | Windows가 거부된 연결을 약 2초 재시도 | 타임아웃을 더 길게 |
| 테스트 TCP 서버가 장시간 후 거부 | `accept()` 없이 backlog가 참 | accept 루프 |

## 직접 실행하고 확인하기

1. `npm run dev` — 정상·지연·오류·TCP 테스트 대상이 보인다.
2. 창 하나에서 `backend\.venv\Scripts\python.exe tests\support\target_server.py`, 다른 창에서
   `npm run dev -- -NoTargetServer`. 첫 창을 끄고 켜며 장애와 복구 이력을 본다.
3. 작업 관리자에서 `pulseops.ioc` 프로세스를 종료하거나
   `backend\.venv\Scripts\python.exe tests\support\suspend.py suspend <pid>` (`resume`으로 해제).
4. `npm run dev -- -NoUi` — CA에서 오는 원시 메시지를 본다.
5. `npm run smoke` — 검증 ID별 결과.

면접 질문과 답의 요점은 [PORTFOLIO.md](PORTFOLIO.md)에 있다.
