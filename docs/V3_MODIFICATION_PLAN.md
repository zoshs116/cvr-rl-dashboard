# CVR Lab-RL DashBoard 수정 플랜

2026-10-27. 사용자 요청 순서에 따라 플랜과 사전 비판 검토를 완료한 다음 구현한다.

## 제품과 데이터의 중심

정책/체크포인트 → 여러 실행 → 신호·로봇 자세·영상·사건·조건. 학습 update와 평가 집계는 실행 step과 섞지 않는다. 보행·조작·이동 등 각 task가 제공하는 신호를 읽되 task에 없는 값은 표시하지 않는다. 새 physics engine이나 robot asset를 만들지 않고 기존 Rerun/MuJoCo·로봇 모델을 활용한다.

## 최종 화면

| 영역 | 수정 내용 |
|---|---|
| 정책 구조 | 기본은 한국어 전체 처리 흐름. 모델 세부/원본 ONNX는 접힌 상세. 입력은 역할·의미별 그룹과 짧은 설명, 처리값/코드는 상세 |
| 실행 기록 | 같은 env/episode의 공통 step/time, 영상·3D/신호 연결, 관절 선택→목표/실측/토크. 사건/관심 구간 저장과 실행 비교 |
| 보상 | 한국어 의미별 그룹, 양/음 실제 기여도, 0값 접기/검색, 실행 기록의 정의와 원본 학습 정의 분리 |
| 학습·평가 | 실제 수집 지표의 한국어 설명, 정확한 update/time/조건 단위, 기존 export·설정 비교 유지 |

상위 메뉴는 기존 3영역을 유지한다. 영상은 실행 기록의 재생 화면에서 기본 MuJoCo/Isaac Sim 두 slot, 소스 교체 가능. 별도 실행끼리의 비교는 경과시간 또는 명시한 사건 정렬이며 같은 원본 시각이라고 주장하지 않는다.

## 공통 구현 경계

1. **의미 명세:** signal/function ID→한국어 이름/설명/분류/단위/출처. 알려진 함수는 검토된 뜻, unknown은 원본 이름과 '설명 미등록'. 단순 자동번역이나 task 이름으로 의미 추측 금지.
2. **확장 manifest:** schema_version, policy/model hash, run ID, source conditions, signal specs, named joints/mapping, robot asset/pose fields, media/frame-time index, events. 경로는 허용된 root와 명시적 asset 범위만 읽는다.
3. **수집:** 기존 Recorder에 선택 신호 명세·joint/pose 및 media association 추가. 앱의 지정 inbox를 opt-in 감시해 완성된 manifest/chunk를 자동 연결. 과거 파일명으로 policy 관계 추정 금지.
4. **3D:** Rerun 0.39에 존재하는 URDF 기능 검증 후 사용. recorded joint/base pose를 변환해 별도 RRD 생성, entity selection event→named joint→signal fields 연결. 없는 world pose는 고정 base/미수집 표시. 기존 센서 renderer 유지.
5. **영상:** media ID/source/provenance/source time↔frame mapping. 실제 MP4/WebM을 안전하게 제공. 수동 파일 연결, Recorder가 저장한 clip 자동 등록, 선택적 자동 capture helper. MuJoCo는 별도 표시용 renderer worker와 기록된 장면/상태로 재렌더. Isaac Lab는 기존 RecordVideo 연결/미디어 등록 adapter를 사용하며 실제 simulator session을 자동 시작하지 않는다.
6. **재생/비교:** 한 공통 커서와 수집 시간, 선택 관절의 실제 데이터만 query. 사건 mark/구간 저장, 동일 신호 다른 실행 비교(좌표/단위/조건 표시). record 원본 쓰기 없음.
7. **샘플 정책:** 실제 checkpoint와 학습/평가·자세/관절·영상이 입증되는 기존 자료를 앱 저장소에 추가 연결. 관련 source hash와 derived 상태를 보존. Isaac 영상/센서가 없으면 빈 slot과 이유; 합성 자료를 실제 사례로 등록하지 않는다.

## 단계별 작업과 통과 기준

- P1 계획/검토: 이 문서와 `V3_CRITICAL_REVIEW.md` 완료. 불가능/미수집/기능지원 구분.
- P2 metadata/meaning: 한국어 명세·구조 summary·API enrichment. 기존 수치/shape/source 불변 검사.
- P3 datasets: 실제 데이터 inventory 확인, 앱 복사본+manifest 준비. pose/joint/time 매핑 숫자로 대조.
- P4 backend: asset/media/RRD/events/import/watch/export worker. hash/path/schema/episode/source validation; 원본 protected project 변경 없음.
- P5 frontend: 그룹/접기/한국어/흐름 표시, 실행 재생 pane, 3D 선택/키보드 대안, 두 media slot, event window/실행 비교. 이름 `CVR Lab-RL DashBoard` 적용.
- P6 중간 검토: 실제 source 없는 기능을 동작한 것처럼 보여주지 않는지, 긴 표/경로/빈 화면/시간 혼동 여부 확인 후 개선 기록.
- P7 검증: API 데이터 정확성·입출력 보호·schema/path·추가 capture가 정책을 호출하지 않는지, 실제 Rerun/영상/time/selection, 모바일·focus·한국어 가독성·조회/비교·다운로드.
- P8 성능: 동일 기록 기준 display pose/FK·생성시간·browser FPS/heap/resource 측정. 로봇 통신 포함 live 지연은 로봇 미연결이므로 측정했다고 주장하지 않음.
- P9 인계: 실제 화면·가이드·검증 보고와 한계 정리. 기존 preview를 종료하고 새 사용자용 앱을 관리 script로 실행해 즉시 확인 가능하게 한다.

## 완료·범위

이 작업의 완료는 실제 기록을 이용한 정책 설명/실행 3D·영상·신호 통합을 사용자가 직접 확인할 수 있는 것, 범용 명세/수집 helper로 새 run을 연결할 수 있는 것이다. 물리 로봇 자동 조종, 모든 vendor driver 자동 발견, 검증된 dynamics digital twin, 없는 Isaac/camera 영상을 만드는 것은 포함하지 않는다. 실제 수집 adapter를 붙여야 live robot 데이터가 나타난다.

공식 참고:
https://rerun.io/examples/robotics/animated_urdf
https://reactflow.dev/learn/layouting/layouting
https://mujoco.readthedocs.io/en/stable/programming/visualization.html
https://isaac-sim.github.io/IsaacLab/v2.2.0/source/how-to/record_video.html

## 완료 기록

P1–P9를 수행했습니다. 기본 화면·자료 정합성·성능 검토 중 발견한 문제와 보완은 `V3_CRITICAL_REVIEW.md`, 실제 확인 범위는 `V3_VALIDATION.md`에 기록했습니다. 실제 로봇 통신·연속 네트워크 스트리밍·없는 Isaac 영상은 완료된 기능으로 표시하지 않았습니다. 상세 실행 명세와 데이터 후보 조사는 앱 문서 및 `/home/hyeon/policy-inspector-research/v3-data-candidates.md`에 보관했습니다.
