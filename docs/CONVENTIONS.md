# 개발 규칙

## 공통

- 필요해지기 전에 추상화하지 않는다. 한 곳에서만 쓰는 인터페이스·팩토리를 만들지 않는다.
- 새 라이브러리는 표준 라이브러리와 기존 의존성으로 어려울 때만 추가하고 DECISIONS.md에 이유를 쓴다.
- 의존성 버전은 고정한다.
- 주석은 "왜"를 쓴다. 코드 식별자와 주석은 영어, 문서는 한국어.
- 기존 코드를 먼저 재사용한다.

## TypeScript / React (`eslint.config.mjs`가 강제)

- 함수형 컴포넌트와 화살표 함수
- `var` 금지, 옵셔널 체이닝(`?.`) 금지 — 명시적인 조건문으로 처리한다.
- `strict: true`, `any` 금지. 외부 입력(IPC, stdout JSON)은 `unknown`으로 받아 검사한다.
- IPC 메시지 타입은 `src/shared/`에 한 번만 정의한다.
- ESLint 규칙: `no-var`, `func-style`, `no-restricted-syntax`의 `ChainExpression`
- 브라우저 기준: Electron 내장 Chromium 하나. 그 버전이 지원하는 기능은 polyfill 없이 쓰고
  다른 브라우저용 fallback은 만들지 않는다. 버전은 PROGRESS.md의 환경 표를 따른다.
- React 성능·구독 규칙은 `pulseops-react`, 화면 설계·접근성은 `pulseops-ui` 스킬을 따른다.

## Python

- Python 3.11+, `ruff`(설정 `ruff.toml`)와 `mypy`(설정 `mypy.ini`)를 통과한다.
- 함수 시그니처에 타입을 쓴다.
- blocking 호출은 asyncio event loop에서 직접 실행하지 않는다.

## PowerShell

- Windows PowerShell 5.1에서 동작해야 한다 (`&&`, 삼항 연산자 없음).
- `.ps1`은 **ASCII만** 사용한다. BOM 없는 UTF-8의 한글은 CP949로 잘못 읽힌다.
- 변수 이름은 대소문자를 구분하지 않는다. `Invoke-Check`의 script block 안에서는 `$Name`,
  `$Command`와 같은 이름의 변수를 쓰지 않는다 (실제로 겪은 버그).
- 결과는 `lib.ps1`의 `Add-Result`, `Invoke-Check`, `Get-Summary`로 보고한다.

## 테스트

- Mock 대신 로컬의 실제 서버(`tests/support`)를 사용한다. 외부 서버에 의존하지 않는다.
- 테스트 IOC는 전용 임의 포트와 접두사를 쓴다.
- 테스트 대상 이름에는 `[TEST]`를 붙여 실제 측정값과 구분한다.
- 고정 `sleep`보다 조건 대기를 사용한다.
- skip, fixme, only, xfail 표시를 남기지 않는다(하네스 검사가 실패한다). 미구현은 smoke의
  `NOT_IMPLEMENTED`와 verify의 E2E ID 목록으로 드러낸다.

## 보안·데이터

- 비밀 값, 개인정보, 실제 회사의 서버 주소를 코드·문서·로그·테스트에 넣지 않는다.
- `.env`, `*.sqlite3`, `*.local.json`, 로그는 커밋하지 않는다.

## Git

| 브랜치 | 용도 |
|---|---|
| `master` | `verify`와 `smoke`를 통과한 상태만. `develop`에서 fast-forward로 반영 |
| `develop` | 일상 작업. 큰 작업은 `feature/<작업 ID>`에서 하고 검증 후 합친다 |

- 커밋 하나에는 한 가지 목적만 담고, 작업 ID 하나를 여러 커밋으로 나눠도 된다.
- 커밋 메시지: `<작업 ID>: <요약>`(ID가 없는 관리 작업은 `chore: <요약>`).
- 커밋 전에 `verify`, `smoke` 결과를 확인한다.
- 커밋·push는 개발자가 요청하거나 승인했을 때 한다. 사용자의 변경을 덮어쓰지 않는다.
