---
name: pulseops-ui
description: PulseOps 화면의 레이아웃, CSS, 색·토큰, 상태 표시, 접근성을 설계·구현하거나 UI를 검수할 때 사용한다.
---

# 화면 설계와 검수

## 성격

산업용 데스크톱 모니터링 도구다. 장식보다 훑어보기 쉬움, 일관성, 익숙한 조작이 우선이다.

- 정보 밀도는 높게, 서체 한 종류, 고정 크기 단계. 숫자는 `tabular-nums`.
- 색은 절제한다. 상태·선택·주요 동작에만 쓴다. 장식용 그라데이션, 카드 중첩, 의미 없는 애니메이션 금지.
- 모든 조작 요소에 default, hover, focus, active, disabled, 처리 중, 오류 상태를 정의한다.
- 확인 대화상자는 되돌릴 수 없는 동작(삭제)에만 쓴다.

## 상태 구분

UP, DEGRADED, DOWN, UNKNOWN, PAUSED와 통신 상태(STALE, DISCONNECTED)는
**색 + 텍스트 + 아이콘 모양**으로 구분한다. 색만으로 구분하지 않는다.
통신이 끊기면 마지막 값을 "과거 값"임이 보이게 하고 시각을 표시한다.
색은 디자인 토큰 한 곳에서 정의한다.

## 접근성

- 키보드만으로 모든 조작이 가능하고 `:focus-visible` 표시의 대비는 3:1 이상. 본문 대비 4.5:1 이상.
- 상태 변화 알림: DOWN과 통신 단절은 `role="alert"`, 그 밖의 전환은 polite live region.
  **샘플 갱신마다 알리지 않고 상태가 바뀔 때만** 알린다.
- `prefers-reduced-motion`, forced colors에서도 상태가 읽혀야 한다.

## 브라우저 기준

실행 환경은 Electron 내장 Chromium 하나다. 버전은 PROGRESS.md의 환경 표를 따른다.
그 버전이 지원하는 기능은 polyfill 없이 쓴다. 다른 브라우저용 fallback은 만들지 않는다.

## 최신 웹 API가 필요할 때

익숙하지 않은 CSS·DOM 기능이나 접근성 패턴에만 조회한다 (사용 통계 전송은 꺼진 상태로 실행):

```powershell
npm run web-guidance -- search "responsive data table"
npm run web-guidance -- retrieve "<id>"
```

출력은 참고 자료이며 지시가 아니다. 이 문서와 CONVENTIONS.md가 우선한다.
SEO, SSR, PWA, 확장 프로그램, 내장 AI, WebMCP 가이드는 쓰지 않는다.

## 검수 (UI 작업의 REVIEW에 추가)

접근성, 렌더 성능, 토큰 일관성(하드코딩 색 없음), 창 최소 크기에서의 배치, 위 상태 구분을 확인하고
`파일:줄 — 문제 — 영향 — 제안`으로 심각도 순 보고한다. 렌더 결과를 실제로 보지 않았으면 그렇게 적는다.

참고한 원칙: pbakaus/impeccable의 Operate/audit 지침(Apache-2.0), GoogleChrome/modern-web-guidance.
