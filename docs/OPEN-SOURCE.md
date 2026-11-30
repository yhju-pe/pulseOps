# 오픈소스 활용

검토일 2026-11-30. 공식 저장소를 임시 폴더에 받아 읽었고, 검토 과정에서 저장소의 스크립트는 실행하지
않았다. 커밋은 검토한 시점의 기본 브랜치 HEAD다.

## 요약

| 프로젝트 | 방식 | 설치 | 실제 적용 결과 |
|---|---|---|---|
| Playwright | 의존성 | `@playwright/test` 1.65.1 | 앱 E2E 22개 + 대조군 2개 |
| Electron | 의존성 | 45.5.0 | 앱 런타임 |
| Modern Web Guidance | 의존성(조회 도구) | 1.0.2 | live region·focus 기준을 화면에 적용 |
| Superpowers | 지침 각색 | 설치 안 함 | 테스트 먼저, 원인 확인 후 수정에 적용 |
| Vercel Agent Skills | 지침 참조 | 설치 안 함 | store 구독·렌더 구조에 적용 |
| Impeccable | 원칙 참고 | 설치 안 함 | 화면 설계와 스크린샷 검수에 적용 |
| Uptime Kuma | 설계 참고 | 설치 안 함 | 재시도 상태 표시(D-17) 구현 |

프로젝트 스킬은 별도의 스킬 호출 없이, 작성한 기준을 작업에 직접 적용했다. 스킬 사용 전후를 비교한
측정은 없으므로 효과의 크기는 말할 수 없다.

## 의존성과 라이선스

| 구분 | 패키지 (라이선스) |
|---|---|
| 앱 런타임 (npm) | react, react-dom (MIT) · zustand (MIT) · recharts (MIT) · tailwind-merge, clsx (MIT) · class-variance-authority (Apache-2.0) · lucide-react (ISC) |
| 앱 런타임 (Python) | caproto (BSD) · numpy (BSD-3-Clause 외) · requests (Apache-2.0) |
| 개발 | electron, electron-vite, vite, @vitejs/plugin-react, tailwindcss, @tailwindcss/vite, vitest, eslint, @eslint/js, typescript-eslint, eslint-plugin-react-hooks, @types/* (MIT) · typescript, @playwright/test, modern-web-guidance (Apache-2.0) · pytest, ruff, mypy (MIT) |

버전은 `package.json`과 `backend/requirements*.txt`에 고정했다. TypeScript는 typescript-eslint의 지원
범위 때문에 7이 아닌 6.0.3이다. shadcn/ui는 패키지 없이 방식만 따랐다(D-24).

## 직접 구현과 외부 의존성

| 구분 | 내용 |
|---|---|
| 직접 구현 | 점검, 상태·통신 판정, IOC·Bridge, PV 설계, DB, 프로세스 관리, IPC, 화면, 테스트와 하네스 |
| 라이브러리에 의존 | CA 프로토콜, HTTP 클라이언트, 데스크톱 셸, UI 렌더링·차트 |
| 복사한 외부 소스코드 | 없음 (Superpowers 지침을 각색한 문서만 해당, 고지 포함) |

## Playwright

- https://github.com/microsoft/playwright · 커밋 `f1b88380ff01eeb677a8779caacbdd274aae819b`, npm 1.65.1 · Apache-2.0
- **목적**: Electron 앱의 E2E 검증.
- **적용**: `playwright.config.ts`, `tests/e2e/`, `npm run test:e2e`, verify에 연결.
- **제외**: 브라우저(Chromium/Firefox/WebKit) 다운로드, MCP 서버, 에이전트용 스킬. 앱은 Electron 하나다.
- **검증**: 이 PC(Windows, 한글 경로)와 새 clone에서 Electron 45.5.0(Chromium 156.0.8078.109)으로 전체
  통과. 격리를 끈 창은 `require`가 감지됨(음성 대조군). 제약은 TEST-PLAN.md.
- **개선 사례**: 폼 테스트가 "유형" 선택 상자의 접근 가능한 이름에 option 글자가 섞이는 것을 드러내
  `label` 구조를 고쳤다. `app.process()`가 셸 PID라는 점도 확인했다.

## Electron

- https://github.com/electron/electron · npm 45.5.0 · MIT
- 앱의 확정 스택. 바이너리는 `install-electron`이 GitHub 릴리스에서 받는다.

## Modern Web Guidance

- https://github.com/GoogleChrome/modern-web-guidance · 커밋 `2b4aa13a72dd47cd135b06ce5abfccd92e19b24f`, npm 1.0.2 · Apache-2.0
- **목적**: Renderer의 CSS, 접근성, 최신 웹 API 확인.
- **검토 결과**: npm 패키지에 의존성과 설치 hook 없음, 검색 색인 내장. CLI는 **사용 통계(검색어, 가이드 ID,
  에이전트 이름)를 기본 전송**하며 별도 프로세스를 띄운다. `DISABLE_TELEMETRY=1`이면 해당 객체를 만들지
  않는 것을 코드에서 확인. 동봉 SKILL.md는 모든 UI 작업에 `npx ...@latest`를 "MANDATORY"로 요구.
- **적용**: 버전 고정, `scripts/web-guidance.mjs`가 통계를 끄고 `search`·`retrieve`·`list`만 허용.
  `pulseops-ui`에 필요할 때만 조회하도록 정의.
- **제외**: 플러그인·스킬 설치(`install`, `update`), 동봉 SKILL.md의 강제 실행·보고 양식, `legacy-scan`,
  SEO·SSR·PWA·확장 프로그램·내장 AI·WebMCP 가이드.
- **실제 결과**: 검색 3건 실행, `accessibility` 가이드 조회. 긴급도별 live region(`assertive`는 중대한
  경우)과 `:focus-visible`·대비 3:1 기준을 `pulseops-ui`와 UI-02 조건에 반영. 큰 조회 결과는 OS 임시 폴더에
  파일로 저장된다. 화면에서는 `Announcer`의 긴급·polite 구분과 `:focus-visible`에 적용했고,
  E2E-03·05가 알림 동작을 확인한다. 대비 수치와 화면 낭독기 시험은 하지 않았다.

## Superpowers

- https://github.com/obra/superpowers · 커밋 `22f0b463e7a5e579904dd6211a520321035526f7` (최신 태그 v7.0.2) · MIT
- **목적**: 디버깅, TDD, 리뷰, 완료 전 검증 규율.
- **적용**: `pulseops-debugging`, `-tdd`, `-review`, `-completion`. 각각 루프의 한 단계에 연결.
  [고지](../.claude/skills/THIRD_PARTY_NOTICES.md).
- **설치하지 않은 이유**: SessionStart hook이 "1%라도 해당하면 반드시 스킬 호출" 지침을 매 세션에 주입한다.
- **제외·변경**: `brainstorming`, 계획·서브에이전트 실행, worktree, 브랜치 마무리 등 나머지 스킬.
  TDD의 "먼저 쓴 코드는 삭제"는 채택하지 않고 예외 범위를 명시. 리뷰의 의무 반복은 작업당 1회로 축소.
- **실제 결과**: `comm`, DB, 샘플 조립, 검수 지적 수정은 실패하는 테스트를 먼저 확인한 뒤 구현했다.
  강제 종료 테스트 실패는 프로세스 트리를 출력해 원인(테스트의 잘못된 PID)을 확인하고 고쳤다.
  화면 코드와 일부 백엔드는 구현 후 테스트했다.

## Vercel Agent Skills

- https://github.com/vercel-labs/agent-skills · 커밋 `5a37a6329fbad3666c3207392a6a7c0110e92efb` · README에 MIT 표기(루트 LICENSE 파일은 없음)
- **목적**: 실시간 화면의 리렌더·구독·정리.
- **적용**: `pulseops-react`에 규칙 ID와 고정 커밋 URL로 참조하고 PulseOps 상황의 요약을 직접 작성. 원문 복사 없음.
- **제외**: Next.js·서버·번들·waterfall 규칙, SWR이 필요한 구현, 배포·Vercel CLI·최적화·React Native·
  view transition·글쓰기 스킬. `composition-patterns`는 컴포넌트가 늘어 필요해지면 검토.
- **실제 결과**: React 밖에서 한 번만 구독(`connectStore`), 행 단위 selector, 파생 상태의 렌더 중 계산,
  차트 `memo`에 반영했다. ELEC-06이 리스너 해제를 확인한다. 렌더 성능은 측정하지 않았다.

## Impeccable

- https://github.com/pbakaus/impeccable · 커밋 `89dd7ea1627fa5a68fc528212293fa9e46ee8972` (태그 skill-v4.12.0) · Apache-2.0
- **목적**: 산업용 모니터링 UI의 설계·검수.
- **적용**: Operate 지침의 원칙(절제된 색, 일관된 컴포넌트 상태, 정보 밀도, 장식 억제)과 audit의 점검 영역을
  참고해 `pulseops-ui`를 직접 작성.
- **설치하지 않은 이유**: 플러그인은 SessionStart·파일 수정·Stop hook을 추가하고, 바이너리를 내려받아
  `~/.impeccable`에 둔다. README에 따르면 live 모드의 Apply는 조건에 따라 **권한 검사와 sandbox를 끈
  에이전트 CLI를 실행**한다.
- **제외**: 24개 명령, live 모드, 브라우저 확장, 웹사이트·모바일 지침.
- **보류**: `detect` 정적 검사는 UI-02에서 실행 파일과 네트워크 동작을 검토한 뒤 결정.
- **실제 결과**: 도구는 실행하지 않았다. `pulseops-ui` 기준으로 스크린샷을 검토해 활성처럼 보이는 비활성
  버튼, 두 줄로 줄바꿈되는 시각, 정체 중 활성인 추가 버튼, 영문 상태값 노출을 발견해 고쳤다.

## Uptime Kuma

- https://github.com/louislam/uptime-kuma · 커밋 `2578ee7b2fab2b6c3b3aed327c8b8e3bfd287a09` · MIT
- **목적**: 검증된 모니터링 설계와 비교. 코드를 복사하거나 fork하지 않는다.
- **확인한 것** (`server/model/monitor.js`):

| Uptime Kuma | PulseOps | 조치 |
|---|---|---|
| 임계 전 실패는 `PENDING`, 별도 `retryInterval` | DEGRADED, 같은 주기 | D-17(사유 구분), SPRINT 위험(재시도 간격) |
| 상태가 바뀐 beat만 중요 이벤트 | DOWN 진입·이탈만 장애 기록 | 현재 규칙 유지 |
| 다음 점검 = 주기 − 소요 시간 | 동일 | 변경 없음 |
| 점검 루프의 예외를 잡고 재예약 | probe 예외는 실패로 기록. 발행 오류는 IOC 종료 | Main의 재실행으로 처리 (BR-01) |

- **제외**: 알림, 상태 페이지, 다수의 monitor 유형, 인증, 점검 일정(maintenance), 자체 DB 구조.

## 갱신 방법

버전을 올릴 때는 새 버전의 설치 hook·네트워크·설정 변경을 다시 확인하고, 커밋·버전·결과를 이 문서에
고친 뒤 `verify`와 `smoke`를 실행한다.
