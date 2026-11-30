---
name: pulseops-review
description: PulseOps 작업의 REVIEW 단계에서 검수를 요청하고 지적을 처리할 때 사용한다.
---

# 검수 요청과 처리 (REVIEW 단계)

점검 항목은 AGENTS.md의 REVIEW 점검표다. 여기서는 절차만 정한다.

1. 작업당 1회. 코드 변경이 있으면 `reviewer` 에이전트에 맡기고, 서브에이전트가 없으면 직접
   diff를 점검표 순서로 읽는다. 문서 오타·주석 수정에는 에이전트를 부르지 않는다.
2. 전달할 것: 작업 ID, 완료 조건, 변경 파일 목록, 이미 실행한 검증. 대화 기록 전체는 넘기지 않는다.
3. 지적은 코드를 확인한 뒤 처리한다. 심각 → 즉시 수정, 중요 → 완료 전 수정,
   사소 → SPRINT.md의 위험 또는 PROGRESS.md에 기록. 틀린 지적은 근거를 들어 반려한다.
4. 에이전트의 "문제 없음"이나 "수정함"은 증거가 아니다. diff와 검증 실행으로 확인한다.

출처: obra/superpowers `requesting-code-review` (MIT) 각색 — [고지](../THIRD_PARTY_NOTICES.md)
