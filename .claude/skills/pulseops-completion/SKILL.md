---
name: pulseops-completion
description: PulseOps 작업을 완료·수정됨·통과라고 말하거나 커밋하기 직전(VERIFY, COMPLETE)에 사용한다.
---

# 증거 먼저 (VERIFY → COMPLETE 단계)

주장하기 전에: 증명할 명령을 정한다 → **지금** 전부 실행한다 → 종료 코드와 항목별 결과를 읽는다 →
결과 그대로 말한다.

| 주장 | 필요한 증거 |
|---|---|
| 테스트·린트·타입 통과 | `npm run verify`의 해당 항목 PASS |
| 실제 EPICS 동작 | `npm run smoke`의 해당 ID PASS |
| 버그 수정 | 원래 증상의 재현 테스트가 수정 전 실패, 수정 후 통과 |
| 요구사항 충족 | SPRINT.md 완료 조건을 한 줄씩 대조 |
| 에이전트가 완료 | diff 확인과 직접 실행 |

종료 코드 `2`는 성공이 아니다. 남은 BLOCKED/NOT_IMPLEMENTED를 이름으로 보고한다.
"아마", "될 것이다"로 검증을 대신하지 않는다.

출처: obra/superpowers `verification-before-completion` (MIT) 각색 — [고지](../THIRD_PARTY_NOTICES.md)
