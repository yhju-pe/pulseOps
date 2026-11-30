---
name: pulseops-react
description: PulseOps Renderer의 React 컴포넌트, Zustand store, IPC 구독, 실시간 차트를 만들거나 리뷰할 때 사용한다.
---

# 실시간 화면 규칙

괄호는 Vercel `react-best-practices`의 규칙 ID다. 판단이 필요하면 그 원문만 연다:
`https://github.com/vercel-labs/agent-skills/blob/5a37a6329fbad3666c3207392a6a7c0110e92efb/skills/react-best-practices/rules/<ID>.md`
원문 예제의 코드 스타일보다 CONVENTIONS.md가 우선한다.

## 갱신과 리렌더

- 컴포넌트는 필요한 값만 selector로 구독한다. 대상 행은 자기 대상의 값만 읽는다.
- 원시 값이 아니라 화면이 쓰는 파생 값(표시 상태, 버튼 가능 여부)을 구독한다 (`rerender-derived-state`).
- 계산으로 얻는 값은 렌더 중에 구한다. effect로 state에 복사하지 않는다 (`rerender-derived-state-no-effect`).
- 클릭할 때만 읽는 값은 구독하지 않고 핸들러에서 읽는다 (`rerender-defer-reads`).
- 컴포넌트 안에 컴포넌트를 정의하지 않는다 (`rerender-no-inline-components`).
- 메모이제이션은 측정 후에 추가한다 (`rerender-memo`).
- heartbeat처럼 화면에 안 보이는 잦은 값은 렌더를 일으키지 않게 둔다 (`rerender-use-ref-transient-values`).

## 데이터와 차트

- 한 샘플의 PV 4개는 같은 timestamp로 묶어 **한 번만** store를 갱신한다 (프로젝트 규칙).
- 차트 이력은 대상별 고정 길이로 자른다. `INVALID` 값은 빈 구간이다 (프로젝트 규칙).

## 구독과 정리

- IPC 구독은 앱에서 한 곳에서 한 번만 한다 (`advanced-init-once`, `client-event-listeners`의 취지.
  SWR은 도입하지 않는다).
- 구독 함수는 해제 함수를 반환하고 effect cleanup에서 호출한다. 개발 모드의 이중 마운트에도
  리스너가 늘지 않아야 한다 (ELEC-06).
- 버튼의 동작은 effect가 아니라 이벤트 핸들러에 둔다 (`rerender-move-effect-to-event`).

제외: Next.js, 서버 컴포넌트, SSR/hydration, SWR, 번들 지연 로딩 규칙.
