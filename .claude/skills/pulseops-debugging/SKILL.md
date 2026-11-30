---
name: pulseops-debugging
description: PulseOps에서 테스트 실패, 버그, 예상 밖 동작이 생겨 FIX 단계에 들어갈 때, 수정안을 내기 전에 사용한다.
---

# 원인 먼저 (작업 루프의 FIX 단계)

1. **재현**: 오류 메시지와 traceback을 끝까지 읽고, 재현 명령을 확정한다. `git diff`로 최근 변경을 본다.
2. **경계별 증거**: 대상 서버 → probe → 상태 머신 → PV → CA → 구독자 → IPC → 화면 중 어디서 값이
   틀어지는지 각 경계의 입출력을 확인한다. 라이브러리 동작은 추측하지 말고 소스나 작은 실험으로 확인한다.
3. **가설 하나**: "X가 원인이다. 근거는 Y" 형태로 쓰고, 한 번에 변수 하나만 바꿔 확인한다.
4. **수정**: 재현 테스트를 먼저 만들고(pulseops-tdd), 원인 지점을 고친다. 곁다리 리팩터링은 하지 않는다.
5. **3회 실패**: 수정을 멈추고 구조를 의심한다. 시도 내용을 PROGRESS.md에 적고, 접근을 바꾼다.
   아키텍처 변경이 필요하면 개발자 승인을 받는다.

시간 문제는 고정 `sleep`을 늘리지 말고 조건 대기(`Recorder.wait_for`)로 해결한다.

출처: obra/superpowers `systematic-debugging` (MIT) 각색 — [고지](../THIRD_PARTY_NOTICES.md)
