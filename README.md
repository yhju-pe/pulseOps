# PulseOps

HTTP·TCP 서비스를 감시하는 Windows 데스크톱 앱. Python 수집기가 결과를 **EPICS PV**로 발행하고,
Electron·React 화면은 **Channel Access 구독**으로 받는다.

![대시보드](docs/images/dashboard.png)

## 학습용 포트폴리오

EPICS 발행·구독, Electron 프로세스 구조, 실시간 데이터의 장애 처리를 **공부하기 위해 만든 개인
프로젝트**다. 실제 서비스에서 운영한 적은 없다.

| 공부하려는 것 | 코드에서 볼 곳 |
|---|---|
| Soft IOC가 값을 발행하는 방법 | `backend/pulseops/monitor.py`, `ioc.py` |
| 구독(monitor)과 polling의 차이 | `backend/pulseops/subscriber.py`, `probes.py` |
| 연결은 살아 있는데 데이터가 멈춘 상황 | `backend/pulseops/comm.py` |
| Main·Preload·Renderer 분리와 IPC | `src/main/`, `src/preload/` |
| 상태에 따른 화면과 버튼 제어 | `src/shared/view.ts` |

구현에는 AI 코딩 도구(Claude Code)를 활용했다. 결과만 받아 두지 않도록 동작 원리를
[학습 노트](docs/LEARNING.md)에 정리했고, [학습 체크리스트](docs/STUDY.md)로 직접 읽고 실행하고
바꿔 보며 확인한다.

## 기능

- HTTP/HTTPS, TCP 대상 등록·수정·삭제 (SQLite에 저장)
- 상태: 정상 / 응답 지연 / 재시도 중 n/m / 장애 / 일시 중지 / 점검 전
- **서비스 장애와 통신 장애를 구분**: IOC 연결이 끊기거나 값이 멈추면 "통신 끊김"·"데이터 정체"로
  표시하고, 마지막 값은 "과거 값"으로 남긴다
- 상태에 따른 버튼 제어, 일시 중지·재개·즉시 점검
- 장애 발생·확인(ACK)·종료 이력. 복구와 "모니터링 중지로 종료"를 구분
- 실시간 응답 시간 차트(측정이 없는 구간은 빈칸), 데스크톱 알림
- 백엔드 프로세스 자동 재시작

| 데이터 정체 | 장애 |
|---|---|
| ![데이터 정체](docs/images/stale.png) | ![장애](docs/images/incident.png) |

스크린샷의 대상은 모두 로컬 테스트 서버다(`[TEST]`). `npm run screenshots`로 다시 만든다.

## 설치와 실행 (Windows PowerShell)

필요: Python 3.11+, Node.js 22.12+, Git. bootstrap은 Electron 바이너리를 내려받는다.

```powershell
npm run bootstrap   # backend\.venv 생성, Python·Node 의존성 설치
npm run doctor      # 환경 검사
npm start           # 빌드 후 앱 실행
```

데이터는 `%APPDATA%\pulseops`에 저장된다(`pulseops.sqlite3`, `logs\ioc.log`, `logs\bridge.log`).

개발과 검증:

```powershell
npm run dev                 # 로컬 테스트 대상 + 앱(HMR). 데이터는 .logs 아래에 분리
npm run dev -- -NoUi        # 앱 없이 IOC + CA 구독자만 콘솔에서
npm run verify              # 하네스·린트·타입·pytest·Vitest·빌드·Playwright
npm run smoke               # 실제 EPICS 통신과 핵심 동작 22항목
npm run screenshots         # 문서용 화면 캡처
```

`verify`와 `smoke`는 로컬 서버만 사용한다. E2E는 창을 숨긴 채 앱을 실행한다.

## 문제 해결

| 증상 | 확인 |
|---|---|
| "UDP 127.0.0.1:5064 is in use" | 다른 PulseOps나 IOC가 실행 중. 종료하거나 `EPICS_CA_SERVER_PORT`와 `EPICS_CAS_SERVER_PORT`를 바꾼다 |
| 백엔드가 계속 재시작 | `npm run doctor`, `%APPDATA%\pulseops\logs` |
| `localhost` 대상이 느림 | IPv6를 먼저 시도한다. `127.0.0.1`을 쓴다 |

## 범위와 한계

- 설치 파일(패키징)은 없다. 저장소에서 실행한다.
- Windows에서만 검증했다. CA는 loopback 전용이며 인증이 없다.
- EPICS 서버와 클라이언트 모두 caproto다. EPICS Base 도구와의 호환은 확인하지 않았다.
- HTTP 본문 검사·인증 헤더, 메일/메신저 알림, 장기 시계열 저장은 MVP 범위 밖이다.

## 문서

| 문서 | 내용 |
|---|---|
| [ARCHITECTURE](docs/ARCHITECTURE.md) | 프로세스, 모듈, 데이터 흐름 |
| [PV-SPEC](docs/PV-SPEC.md) | PV와 상태 전환 명세 |
| [LEARNING](docs/LEARNING.md) | 핵심 기술의 동작 원리와 코드 |
| [STUDY](docs/STUDY.md) | 학습 체크리스트 |
| [PORTFOLIO](docs/PORTFOLIO.md) | 프로젝트 설명과 면접 질문 |
| [PROGRESS](docs/PROGRESS.md) | 실제 검증 결과와 남은 일 |
| [OPEN-SOURCE](docs/OPEN-SOURCE.md) | 의존성과 활용 내역 |

개발 규칙과 AI 도구에 준 작업 지침은 [AGENTS.md](AGENTS.md)에 있다.
