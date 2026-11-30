# 포트폴리오·면접 자료

## 한 줄 설명

HTTP·TCP 서비스를 감시하는 데스크톱 앱. 점검 결과를 EPICS PV로 발행하고 구독해 보여 주며,
**"서비스가 죽었다"와 "내가 보는 데이터를 믿을 수 없다"를 구분**한다.

## 구성

React 19 · TypeScript · Electron · Zustand · Recharts · Tailwind · Python(asyncio, caproto) · SQLite ·
Vitest · pytest · Playwright. 프로세스 4종(Renderer, Main, IOC, Bridge). 구조는
[ARCHITECTURE.md](ARCHITECTURE.md).

## 보여줄 순서 (5분 시연)

1. `npm run dev` — 정상·지연·장애 대상이 올라오는 것을 보인다.
2. 장애 대상에서 "장애 확인" — 상태는 그대로 "장애"임을 짚는다(ACK ≠ 복구).
3. `npm run dev -- -NoTargetServer` 구성에서 대상 서버를 껐다 켜 DOWN → 복구와 이력을 보인다.
4. IOC 프로세스를 일시 정지(`tests/support/suspend.py suspend <pid>`) — "데이터 정체"와 버튼 비활성.
5. IOC를 종료 — "통신 끊김" 후 자동 재시작과 재구독.

## 문제 해결 사례

실제 개발 중 발생해 확인하고 고친 것만 적는다.

| 문제 | 원인을 찾은 방법 | 해결 |
|---|---|---|
| 한글 대상 이름이 구독자에게 오지 않음 | PV 하나만 격리해 재현 | numpy 없는 caproto가 CHAR를 signed로 처리. 의존성 추가 |
| 실패한 응답 시간의 알람이 `NO_ALARM` | 통합 테스트 실패 → caproto `write` 소스 확인 | 한계값 검사가 알람을 초기화. 내부 쓰기는 `verify_value=False` |
| IOC가 멈춰도 화면은 정상 | TCP가 살아 있으면 CA가 오류를 알리지 않음 | heartbeat 값의 변화로 판정, 실제 프로세스 정지로 검증 |
| 장애 중 IOC 재시작 후 "재시도"로 표시 | 독립 검수 | 열린 장애는 성공 전까지 DOWN(`restore_outage`) |
| 같은 경고가 두 번째부터 낭독되지 않을 구조 | 독립 검수 | 알림마다 DOM 노드 교체 |
| "앱을 강제 종료해도 Python이 남는다"는 테스트 실패 | 프로세스 트리를 출력 | 테스트가 셸의 PID를 종료하고 있었음. 실제 main PID로 수정 |
| 비활성 버튼이 활성처럼 보임, 시각이 두 줄 | 자동 테스트 통과 후 스크린샷 검토 | 비활성 스타일, `HH:mm:ss` |

## 예상 질문과 답의 요점

**왜 EPICS인가?** 값·시각·알람을 함께 push하는 발행-구독 구조를 학습하고, 수집과 표시를 분리하기
위해서다. 이 규모의 모니터링만이라면 WebSocket으로도 충분하다는 한계도 말한다.

**Polling과 Subscription의 차이는?** 점검 대상에는 polling(요청해야 알 수 있음), IOC와 화면 사이에는
subscription(변하면 서버가 보냄). subscription은 "아무것도 안 옴"을 구분하지 못해 heartbeat가 필요하다.

**프로세스를 왜 나눴나?** IOC 장애를 실제로 겪고 표시할 수 있고, 화면 값이 반드시 CA를 거친다.
비용은 프로세스 관리와 메시지 직렬화다.

**상태의 원천은 어디인가?** 서비스 상태는 IOC, 통신 상태는 Bridge. 화면은 둘을 조합만 한다.
명령 후에도 IOC가 발행한 값을 받아야 바뀐다.

**Renderer가 해킹당하면?** Node 접근이 없고 함수 7개만 호출할 수 있다. 입력은 Main과 IOC가 검증한다.
다만 대상 등록으로 임의 주소를 점검하게 만들 수는 있다(앱의 본래 기능).

**어떻게 테스트했나?** 순수 로직(상태·통신·표시 규칙)은 단위 테스트, 통신은 실제 프로세스와 실제 CA,
화면은 Playwright. 장애는 mock이 아니라 서버 중단, 프로세스 종료·정지로 만든다.

**부족한 점은?** 설치 패키징 없음, 부하 시험 없음, EPICS Base 상호 운용 미검증, CA 인증 없음,
정지한 IOC에 보낸 명령의 만료 처리 없음.

## 개발 방식

AI 코딩 에이전트와 함께 개발했다. 에이전트가 따를 규칙과 실행 가능한 검증(verify, smoke)을 먼저
만들고, 작업 단위로 테스트·독립 검수·재검증했다. 면접 전에는 [LEARNING.md](LEARNING.md)의 코드를
직접 따라 읽고, 위 시연을 스스로 실행해 보는 것을 권장한다.
