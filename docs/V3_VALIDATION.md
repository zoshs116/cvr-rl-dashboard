# V3 실제 사용 검증

2026-10-27. 합성 데모 기록을 제품에 추가하지 않고 기존 실제 정책·실행을 앱 저장소 복사본에 연결해 검사했습니다.

## 결과

- Python/API/수집 검증 **24 passed**,5.71초. Starlette/httpx deprecation 경고1개가 있으며 테스트 실패는 없습니다. `artifacts/v3-tests.log`.
- TypeScript와 production build 성공. ECharts/ReactFlow를 포함한 메인 번들과 약52MB WebViewer Wasm의 크기 경고는 남아 있습니다.3D 코드는 요청할 때 로드합니다.
- 실제 브라우저에서9개 묶음의 사용 흐름 검사 완료: 처리 흐름과 모델 상세, 한국어 입력과 이력, 실제3D/영상/관절 연결, 양방향 시간 조작, 관심 구간/실행 비교, 강조 영상 생성, CSV 다운로드, 보상/라이다 참고 자료, 학습/평가.
- JavaScript 예외0건, 외부 네트워크 요청0건. Pretendard 로딩 확인.3D 메시를 클릭해 `RL_thigh_joint`가 선택되고 그래프가 바뀌는 것과 키보드 관절 선택 대안을 모두 확인했습니다.
- 1600/1280/1024/768/390px에서 문서 가로 넘침 없음. 모델 목록→상세→Escape, focus 복귀, 모바일 탐색을 확인했습니다. 전체 screen reader 감사나 WCAG 인증을 의미하지는 않습니다.

## 숫자와 출처

- 같은 ONNX SHA256으로7895 정책과 두 실행을 연결했습니다.9cm/case76은1,251표본,8cm/case69는 종료 뒤 반복된 suffix를 제외한814표본입니다.
- 기존 원본 등록 파일38개를 SHA256과 대조해 불일치0건. 새 예제는 원본 정책·NPZ·장면·영상의 해시와 경로를 보존합니다. 원래 학습 프로젝트에서 제어 루프·정책·보상·설정을 수정하지 않았습니다.
- 원본 실행9.0초(step450) ↔ 원본 MuJoCo 영상1.3초를 검증했습니다. 영상 크기1280×720,50fps. 출처의 첫 프레임385와 시작7.7초를 기준으로 연결했습니다.
- 실제31개 자세에서 독립 URDF FK와 MuJoCo mj_forward를 비교했습니다.12관절×31표본의 위치 차이는 최대4.58×10⁻¹⁶m, 발 접촉 중심은5.64×10⁻¹⁶m입니다. URDF 발 frame과 MuJoCo contact geom 중심의2mm 정의 차이는 별도로 처리했습니다. 이 검사는 실제 로봇의 기구 오차나 동역학 정확도 검증이 아닙니다.
- Rerun RRD 생성은1251행 기준 약0.18–0.19초, 파일 약24MB였습니다. 메시·원본 기록 기준이며 모든 자산에서 같은 성능을 보장하지 않습니다.
- RTX5080 하드웨어 OpenGL에서 로딩 후 전면 표시 상태의 UI rAF는 약60Hz였습니다. 재생1.2초 후450→512step으로 진행했습니다(50Hz 원본, 시험 조작 시간 포함). rAF는 화면 callback 주기이며3D 실제 렌더 FPS나 실물 통신 지연 수치가 아닙니다.
- 재진입 직후에는 초기 파일 로딩 때문에 rAF가 낮게 잡혔습니다. 초기 탐색 결과를 삭제하지 않고 별도 보존했으며, 로딩 뒤 별도 프로파일과 구분합니다. 첫3D 로드 비용과 GPU 가속 의존성은 남습니다. `artifacts/v3-browser-report.json`, `v3-gpu-profile.json`, `v3-alignment.json`.

## 실제 사용 범위와 남은 한계

- 신호·관절·상태·영상·학습·평가는 기록된 범위만 보여줍니다. 자동 원인 진단이나 성공률 생성 기능은 없습니다.
-7895 예제의 토크, 원본 정책 출력, 전체547차원 입력, 매 step 보상, Isaac 영상, 카메라 원본은 없습니다. 기본 두 영상 칸 중 Isaac은 미수집입니다. 라이다 고도 맵은 별도 참고 자료입니다.
- URDF/메시와 named joint를 활용한 기록 재생입니다. MuJoCo의 광원·그림자·재질과 같은 화면이 아니며 실물 통신, 물리 예측, 검증된 dynamics twin을 제공하지 않습니다.
- 관절 매핑은 범용 명세를 사용하며 단순 arm/fixed-base 사례도 검사했습니다. 재렌더 worker는 현재 free-root+named-joint MuJoCo 상태 형식입니다. 임의 Isaac 장면을 자동 변환해 다시 렌더하지 않습니다.
- 자동 연결은 opt-in inbox의 policy ID와 모델 SHA256이 일치하는 manifest만 처리합니다. 새 신호 chunk는 따라갈 수 있지만 실제 로봇/센서 driver나 연속 Rerun 네트워크 스트리밍 adapter는 별도 연동해야 합니다.
- RGB 자동 capture는 주어진 렌더 프레임만 별도 encoder에서 처리합니다. 선택 대상·간격·저장량·누락을 관리하며 원래 정책 루프의 수집 비용은 따로 측정해야 합니다. 사건 전 버퍼는 없습니다.
- ZIP은 설정·평가·실행 메타데이터 묶음이며 모델/영상/원본 전체의 백업 파일은 아닙니다.

## 화면과 도구

- `artifacts/v3-model.png`: 기본 처리 흐름과 신경망 요약.
- `artifacts/v3-inputs.png`, `v3-mobile.png`: 입력 그룹과 한국어 설명.
- `artifacts/v3-replay.png`: 기존 Rerun URDF+지형, 두 영상 칸, 관절 선택.
- `artifacts/v3-comparison.png`, `v3-rewards.png`, `v3-evaluation.png`: 실제 비교·보상 정의·평가.
- 재검증 도구: `tools/verify_ui_v3.py`, `tools/profile_v3_ui.py`, `tools/verify_v3_alignment.py`, `tests/test_experience.py`.

[사용 가이드](V3_USAGE_GUIDE.md) · [수정 플랜](V3_MODIFICATION_PLAN.md) · [검토와 보완](V3_CRITICAL_REVIEW.md)
