---
name: pulseops-tdd
description: PulseOps의 동작(상태 판정, 통신, IPC, store, 버튼 규칙)을 새로 만들거나 버그를 고칠 때 IMPLEMENT 직전에 사용한다.
---

# 실패하는 테스트 먼저 (IMPLEMENT ↔ TEST 단계)

1. 동작 하나를 보여 주는 가장 작은 테스트를 쓴다.
2. 실행해서 **기대한 이유로** 실패하는지 확인한다. 처음부터 통과하면 테스트가 틀린 것이다.
3. 통과에 필요한 최소 코드를 쓴다.
4. 통과를 확인하고, 통과한 상태에서만 정리한다.

- Mock보다 `tests/support`의 실제 서버와 실제 CA를 사용한다.
- 시간 의존 로직은 시계를 인자로 주입해 `sleep` 없이 검증한다.
- 검사가 실패할 수 있음을 확인하기 어려운 보안 검사는 음성 대조군을 둔다
  (예: `tests/e2e/electron-probe.spec.ts`).

적용하지 않는 경우: 설정 파일, 문서, 버릴 목적의 탐색 코드(결론을 테스트로 남긴다), 화면의 시각 조정.
이미 작성한 코드를 삭제하고 다시 쓰라는 원본 규칙은 채택하지 않는다.

출처: obra/superpowers `test-driven-development` (MIT) 각색 — [고지](../THIRD_PARTY_NOTICES.md)
