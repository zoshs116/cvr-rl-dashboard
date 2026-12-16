# 수정 플랜의 사전 비판 검토와 보완

2026-10-27. 구현 전 판단이며, 아래 판정을 실제 화면·검증 단계에서 다시 대조한다.

| 우려 | 판정과 보완 |
|---|---|
| 모든 신호를 추가하면 표가 더 길어진다 | 의미별 그룹과 preset, 기본 2–3개 신호. 데이터가 존재하는 그룹만 제공. 상세 원본은 접기 |
| 한국어가 정확한 수식/단위를 가린다 | 한 줄 쉬운 설명+원본 ID/코드 상세. reward의 의도/부호는 원본 함수·weight를 확인한 항목만. unknown 유지 |
| term history=0이 실제 입력 이력 0처럼 보인다 | group history와 처리 순서를 우선 표시하고 term override는 상세. 미지정은 미수집과 다르게 표시 |
| 3D를 새로 구현하면 범용성과 품질이 떨어진다 | Rerun의 고정 버전에서 실제 모델 로딩 검증. 동일 visual mesh와 named joint 변환. shader/조명은 MuJoCo와 다름을 명시 |
| URDF와 mjcf 관절 순서가 다르다 | 숫자 index가 아닌 명시 joint name mapping, quat 순서/단위/frame 계약. root pose 없는 경우 이동을 생성하지 않음 |
| 화면 속 로봇이 움직이면 physics가 검증된 듯 보인다 | '기록된 자세 재생/실측 상태' 표기. 힘·접촉은 기록값만 표시. 자체 dynamics 추정 안 함 |
| 원본 영상 두 개가 없어 비교가 가짜가 된다 | MuJoCo/Isaac 두 slot 유지하되 존재하는 실제 media만. 미수집 상태/연결 action. 서로 다른 rollout은 경과시간 비교 |
| 모든 실행 자동 녹화가 정책 속도를 바꾼다 | opt-in 대상/cadence/저장 상한. camera frame 저장과 렌더 worker 분리. 실패 전 영상은 buffer/충분한 state 필요 |
| 자동 연결이 잘못된 policy/episode를 합친다 | policy/hash/run/episode와 source manifest. 지정 inbox만 감시. 기존 자료 수동 검증과 source 별도 보존 |
| 관절 클릭만 가능하면 접근성이 낮다 | named joint select/list가 같은 action을 수행. focus/Escape/native dialog·범례/수치 표 대안 |
| 선택 cursor가 3D/영상/그래프를 반복 갱신하며 흔들린다 | timeline/selection 하나, sender/last time guard, 영상 interpolation과 실제 frame time 표시, run/env 전환 때 source 취소 |
| 그래프·video·RRD를 모두 처음부터 로드하면 무겁다 | 재생 pane 선택 시 lazy load. 실제 data 없는 카메라 slot은 decoder/GPU 생성 안 함. 제한한 clip/row query |
| 실제 샘플이 시연 한 개라 과대평가한다 | 기존 실제 정책+여러 run을 연결, 선택 사례임을 표시. 전체 성공률과 구별. source/hash/누락 목록 제공 |

## 사전 결론

범용 기능은 metadata와 시간 연결에 집중하고, 로봇별 차이는 mapping/adapter로 한정한다. 새로운 상위 메뉴를 늘리지 않고 관련 화면 안에서 탭/접기를 사용한다. 처음 표시되는 화면에 큰 원본 JSON·함수 경로·0 보상을 몰아넣지 않는다. 구현 중간 검토 결과와 검증 수치는 이 문서 뒤에 추가한다.

## 구현 중 재검토와 실제 보완

- **자료 정합성:** 영상은 case76의 axis44, 관절은 SDK의 FR/FL/RR/RL 순서, root 회전은 wxyz입니다. Rerun에서는 xyzw로 바꾸고 관절 이름으로 연결했습니다. post-integration 위치·속도와 직전 적용 목표를 구분했습니다. 없는 토크·행동·보상을 추정해 채우지 않았습니다.
- **관측 이력:** term history0이 group history5를 가리지 않도록 적용 이력을 분리했습니다. 원본 term/group 설정도 상세에 보존했습니다.
- **연결도 가독성:** 340개 ONNX 연산을 전부 축소하면 글씨가 작아졌습니다. 기본은 처리 흐름과 입력·모델·출력 요약으로 바꾸고 실제 연결도는 필요할 때 엽니다. 핵심 연산 보기는 실제 ONNX 경로를 따라 중간 연산을 접습니다.
- **입력 그룹:** 좁은 화면에서6개 역할 버튼이 넘치고 critic 이름이 중복됐습니다. 입력 그룹 선택 하나로 바꿨습니다. 연산 검색과 관측 검색의 상태가 섞이는 문제도 분리했습니다.
- **3D 품질:** 원본 URDF의 중복 material은 표시용 복사본만 정리했습니다. 각 지형 요소에 world frame을 명시해 좌표계 경고를 해결했습니다. 원본 메시를 사용하지만 MuJoCo의 조명·재질과 동등하다고 주장하지 않습니다.
- **공통 시간:** Rerun 자체 재생이 앱 cursor와 경쟁하는 현상을 고쳤습니다. 원본 실행9.0초와 영상1.3초의 대응을 확인했습니다. 재생은 저장 시간과 실제 경과시간을 맞추며 화면 갱신 때 필요한 표본으로 이동합니다. 자동 RGB 클립은 프레임별 원래 시간을 보존합니다.
- **영상 생성:** 저장 상태·장면·메시의 SHA256을 확인한 후 별도 MuJoCo worker에서 mj_forward/render를 호출합니다. 원본 정책이나 물리 적분을 다시 실행하지 않습니다. 같은 실행에 영상이 추가될 때는 SQLite transaction으로 보호합니다.
- **범용성:** Go2 외 단순 arm URDF, 회전 관절, 고정 base, 토크 미수집 조건도 검사했습니다. 모든 URDF 재질/메시의 동일 품질을 보장하지는 않습니다. 현재 MuJoCo 재렌더 adapter는 free-root와 named-joint 저장 상태에 한정됩니다.
- **수집 비용:** 영상 encoder와 표시 renderer는 제어 루프에서 분리했습니다. RGB 프레임 생성·CPU 복사 비용은 남습니다. 자동 수집은 opt-in이며 누락·오류·저장 한도를 확인해야 합니다. 이벤트 전 버퍼는 제공하지 않습니다.
- **실시간 범위:** 새 chunk의 신호 갱신과 기록 재생을 제공합니다. 실제 로봇 통신과 연속 Rerun 네트워크 스트리밍은 별도 adapter가 필요합니다. 로봇 연결 없이 통신 지연 수치를 만들지 않았습니다.

## 최종 판단

기본 화면은 작은 수의 한국어 요약과 선택 값에 집중하고 원본 코드·전체 목록은 상세로 이동했습니다. 같은 실행의 시간·관절·원본 출처를 보존했으며 다른 정책의 데이터나 미수집 신호를 합치지 않았습니다. 문서와 실제 테스트의 범위는 `V3_VALIDATION.md`에 구분했습니다.
