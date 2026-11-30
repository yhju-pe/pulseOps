# PulseOps

Electron · React · TypeScript · Python · EPICS 기반의 실시간 서버/네트워크 모니터링 데스크톱 애플리케이션.

현재 상태: 백엔드 PoC와 개발 하네스 구성. Electron 화면은 아직 없다.

## 시작하기 (Windows PowerShell)

필요: Python 3.11+, Node.js 22.12+, Git. bootstrap은 Electron 바이너리를 내려받는다.

```powershell
npm run bootstrap   # backend\.venv 생성, 의존성 설치
npm run doctor      # 환경 검사
npm run dev         # 로컬 테스트 대상 + Soft IOC + PV 구독자 (Ctrl+C 종료)
npm run verify      # 하네스·린트·타입·테스트·빌드
npm run smoke       # 실제 EPICS 통신 검증
npm run test:e2e    # Playwright + Electron (현재는 자동화 가능 여부만)
```

직접 지정한 대상 파일로 실행: `npm run dev -- -Config backend\targets.example.json`
(예제는 외부의 `https://example.com`과 로컬 8000 포트를 점검한다.)

`npm run` 없이 `scripts\*.ps1`을 직접 실행해도 된다.
`verify`와 `smoke`의 종료 코드 `2`는 아직 구현되지 않은 항목이 있다는 뜻이다.

## 문서

에이전트와 개발자 모두 [AGENTS.md](AGENTS.md)에서 시작한다.
처음 코드를 읽는다면 [ARCHITECTURE.md](docs/ARCHITECTURE.md) → [LEARNING.md](docs/LEARNING.md) 순서를 권장한다.
현재 진행 상황은 [PROGRESS.md](docs/PROGRESS.md)에 있다.
