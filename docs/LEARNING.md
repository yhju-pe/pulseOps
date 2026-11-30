# 학습 노트

구조는 [ARCHITECTURE.md](ARCHITECTURE.md), PV 정의는 [PV-SPEC.md](PV-SPEC.md), 선택 이유는
[DECISIONS.md](DECISIONS.md)를 본다. 여기서는 동작 원리를 설명한다.

## EPICS (구현됨)

### 왜 쓰는가

가속기 같은 장비 제어에서 "값을 내는 쪽"과 "보는 쪽"을 분리하는 표준이다.
이 프로젝트에서는 수집기와 화면을 분리하고, 값·시각·알람을 함께 push하는 구조를 제공한다.

### 핵심 개념

- **PV**: 이름으로 접근하는 값. timestamp와 알람(status, severity)이 함께 간다.
- **IOC**: PV를 제공하는 서버. 장비 없이 소프트웨어만 있으면 Soft IOC.
- **Channel Access**: 클라이언트가 UDP로 PV 이름을 검색하고, 찾은 서버와 TCP로 통신한다.
- **monitor**: 한 번 구독하면 서버가 갱신을 보낸다. polling이 아니다.

### 데이터 순서

점검 → 상태 판정 → PV 4개 쓰기(같은 timestamp, `STATE` 마지막) → CA monitor → 구독자 콜백 → JSON 한 줄.

### 코드 동작

1. **점검** (`probes.py`): `time.perf_counter()`로 측정. HTTP는 `stream=True`라 응답 헤더까지의
   시간이며, 매번 새 연결이라 DNS·TCP·TLS가 포함된다. `requests` timeout은 전체 시간이 아니라
   연결과 각 수신 대기의 제한이다. 프록시 환경 변수는 무시한다.
2. **동시성** (`ioc.py`): CA 서버와 점검 루프가 asyncio loop 하나에서 돈다. blocking 점검은
   `asyncio.to_thread`로 넘긴다. 직접 부르면 타임아웃 동안 PV 응답이 멈춘다.
   대상마다 `점검 → 발행 → 남은 주기 대기`라 점검이 겹치지 않는다.
3. **일시중지 경합**: 진행 중인 점검의 늦은 결과가 PAUSED를 덮을 수 있다. `generation`이 달라진
   결과는 버리고, `lock`으로 PV 쓰기 중간의 끼어들기를 막고, `changed` 이벤트로 루프를 깨운다.
4. **명령 PV** (`pvs.py`): `ENABLED`에 쓰면 caproto가 `verify_value`를 호출하고 여기서 콜백을
   실행한다. 결과 PV는 `check_access`가 `READ`만 반환한다. 읽기 전용 PV에 쓰면 거부 응답이 오지 않고
   클라이언트가 타임아웃되므로, 화면의 명령 처리는 접근 권한과 타임아웃을 확인해야 한다.
5. **구독** (`subscriber.py`): `SYS:TARGETS`를 받아 대상 PV를 추가 구독한다. `time` 타입으로 값,
   timestamp, severity를 받는다. caproto는 콜백을 약한 참조로 보관하므로 `self._callbacks`에
   붙잡아야 한다. 빠뜨리면 **오류 없이** 이벤트가 끊긴다.

### 장애 처리

- 대상 장애: 연속 실패 수로 DEGRADED → DOWN, 성공 한 번에 복구.
- IOC 종료: 연결 콜백 `disconnected`. 재시작하면 caproto가 재검색하고 구독을 복원한다.
- IOC 정지(연결 유지): heartbeat로 STALE 판정 (아래).

### STALE과 통신 장애 감지 (`comm.py`, `subscriber.py`)

문제: TCP 연결이 살아 있으면 CA는 아무 오류도 알리지 않는다. IOC가 멈추면 화면은 옛 값을 정상처럼 보여 준다.

```python
def heartbeat(self, value):
    if self._value is not None and value != self._value:
        self._changed_at = self._clock()   # 값이 "바뀐" 시각만 생존 증거
    self._value = value
```

- 첫 수신값은 증거가 아니다. 정지한 IOC도 새 구독에는 마지막 값을 보낸다.
- 비교에는 구독자의 `time.monotonic()`을 쓴다. IOC와 시계가 달라도, 시계가 바뀌어도 영향이 없다.
- "이벤트가 오지 않음"은 콜백으로 알 수 없으므로 `Subscriber._tick`이 0.25초마다 평가한다.
- CA 콜백 thread와 timer thread가 함께 접근하므로 lock으로 보호하고, 상태가 바뀔 때만 출력한다.
- 서비스 `STATE`는 건드리지 않는다. 화면이 두 값을 합쳐 표시 상태를 만든다.
- 검증: `tests/support/suspend.py`로 실제 IOC를 얼려 5초 안에 STALE, 연결 유지, 재개 시 복귀를
  확인한다 (`test_ca_integration.py`, smoke EPICS-06·STATE-08).

### 겪은 문제

| 증상 | 원인 | 해결 |
|---|---|---|
| 한글 `NAME` 미수신 | numpy 없이는 caproto CHAR가 signed라 `OverflowError` | numpy 추가 |
| 실패한 `LATENCY`가 `NO_ALARM` | 숫자형 한계값 검사가 알람을 초기화 | `verify_value=False`로 쓰기 |
| 긴 문자열 잘림 | `DBR_STRING`은 40바이트 | CHAR waveform에 UTF-8 |
| TCP 거부가 `timeout`으로 보임 | Windows는 거부된 연결을 약 2초 재시도 | 타임아웃을 그보다 길게 |
| 장시간 실행 시 TCP 테스트 대상이 거부 | `accept()` 없이 backlog가 참 | 테스트 서버에 accept 루프 |

### 면접 질문

- polling과 monitor의 차이는? CA에서 PV를 어떻게 찾는가?
- timestamp를 클라이언트가 아니라 IOC가 붙이는 이유는?
- 연결이 살아 있어도 데이터가 오래될 수 있는 경우와 감지 방법은?
- asyncio에서 blocking 함수를 호출하면 무슨 일이 생기는가?

## Electron (개념 — 아직 구현 전, UI-01)

- **왜**: 웹 기술로 데스크톱 앱을 만들고, Python 프로세스를 앱 수명에 묶을 수 있다.
- **Main**: Node 권한을 가진 프로세스. 창과 자식 프로세스를 관리한다.
- **Renderer**: 화면. 웹 페이지처럼 권한을 제한한다.
- **Preload**: 둘 사이에서 `contextBridge`로 허용한 함수만 노출한다.
- Context Isolation은 preload와 페이지의 JavaScript 환경을 분리하고, Node Integration을 끄면
  페이지에서 `require`를 쓸 수 없다. 스크립트가 주입돼도 OS에 닿지 못하게 하는 장치다.

## Playwright로 Electron 검사

`_electron.launch`가 앱을 실행하고, `firstWindow()`는 Renderer를, `app.evaluate()`는 Main을 조사한다.
보안 검사는 "`require`가 없다"만 보면 검사 자체가 고장 나도 통과할 수 있으므로, 일부러 격리를 끈
창에서 `require`가 **보이는지** 확인하는 음성 대조군을 둔다 (`tests/e2e/electron-probe.spec.ts`).
앱 안의 Node 버전(Electron 내장)은 PC의 Node와 다르다.

## 직접 실행하고 확인하기

1. `npm run bootstrap` 후 `npm run dev` — 구독자 출력에서 `test-ok`는 UP, `test-slow`는
   DEGRADED, `test-error`는 DOWN이 되는지 본다.
2. 대상 장애 재현: 창 하나에서 `backend\.venv\Scripts\python.exe tests\support\target_server.py`,
   다른 창에서 `npm run dev -- -NoTargetServer`. 첫 창을 끄고 켜며 DOWN → UP을 본다.
3. `npm run smoke` — 검증 ID별 결과를 본다. IOC 강제 종료와 재연결까지 자동으로 수행한다.
