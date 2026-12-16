# V4 구현 플랜 — 연구 흐름·TensorBoard형 차트·확대3D 분석

2026-10-27. 사용자 요청에 따라 이 계획과 비판 검토를 먼저 작성한 뒤 구현한다. 기존 로컬 대시보드와 실제 정책 자료를 사용한다. 새 합성 데모·로봇 제어·원본 학습 코드 변경·외부 공개는 포함하지 않는다.

## 목표

정책/실행 선택 → 확인 목적/관절 선택 → 같은 시각의 자세·영상·신호 확인 → 큰3D 화면에서 관절을 선택하고 바로 측면 분석 → 관심 구간·비교·내보내기.

기존 V4 연구 플랜의 P1–P4를 이번 수정에 포함한다. 라이브 연결 P5는 실제 수신 adapter가 필요한 별도 단계로 유지하고, 이번 기록 재생을 실시간 로봇 기능으로 표시하지 않는다.

## 확정할 화면과 동작

### 1. 공통 탐색과 색상

- CVR Lab-RL DashBoard 이름과 정책 구조/실행 기록/학습·평가3영역 유지.
- desktop sidebar에 접기/펼치기 버튼. 접으면 좁은 icon rail, tooltip/aria-label과 활성 표시 유지. 정책 선택은 상단에서도 가능하다. 상태는 localStorage에 보관한다.
- 청회색 작업 배경, 짙은 남색 탐색 영역, 흰 분석 카드, 엷은 청색 section header. 본문/경계/선택이 구분되도록 하고 과한 채색은 피한다.
- 주황색은 선택 관절/실제 값의 포인트, 청색은 목표값, 보라색은 오차에 사용한다. 색 외에도 선 종류·이름·선택 표시를 제공한다. 본문14px 수준과 숫자 대비 유지.

### 2. 분석 화면의 자세·영상

- Rerun/영상은 좌우 동일 너비와 같은 뷰포트 높이. 영상의 원본 비율은 유지한다.
- 상단의 `영상: MuJoCo ▾` 선택 하나로 MuJoCo/Isaac Sim 전환. 미수집 Isaac 칸이 항상 추가 공간을 차지하지 않게 한다. 클립 선택·연결·저장은 유지한다.
-3D 보기로 전환하면 연결된 모델을 로드하고 추가 열기 버튼을 없앤다. 로딩·오류·미수집 구분.
- 공통 시간축은 영상 바로 아래. 재생/정지·시각·step 입력·사건 이동을 한 위치에 둔다.
- 같은 관절 선택 상태를3D·관절 목록·그래프·확대 화면에서 공유한다.

### 3. 큰3D 분석 화면

-3D 카드의 `확대해서 분석` 버튼으로 viewport를 대부분 차지하는 dialog workspace를 연다. 실제 simulator GUI처럼 큰 장면과 시간 제어를 함께 제공한다.
- 화면 중앙/왼쪽은3D, 하단은 공통 재생/정지·이전/다음·시간축. 오른쪽은 관절 선택 후 바로 나타나는 inspector.
- 관절을 클릭하면 해당 child-link의 visual geometry를 주황색으로 강조한다. 새 관절 선택/해제 시 원래 재질로 복구한다. 모델 root/배경 클릭을 임의 관절로 매핑하지 않는다.
- inspector에 관절 이름, 선택 시각, 기록된 위치/목표/오차/속도/토크의 값·단위·출처, TensorBoard형 작은 그래프를 제공한다. 없는 채널은 미수집으로 표시한다.
- orbit/pan/zoom은 기존 Rerun 카메라 조작을 사용한다. 카메라 복귀 동작과 조작 안내를 제공한다. 확대 모드에서도 관절 select로 같은 기능에 접근할 수 있다.
- normal/expanded 화면은 공통 step/selection을 보존한다. 동시에 두 개의 무거운 WebViewer를 활성화하지 않는다. 확대/닫기 전환에서 camera state는 가능한 공식 API 범위로 유지하고, 지원 안 되는 카메라 직렬화를 완료했다고 주장하지 않는다.
- native dialog의 Escape·focus 복귀·키보드 탐색을 유지한다. 좁은 화면은 장면/관절 패널 탭 또는 세로 배치로 바꾼다.

### 4. TensorBoard형 그래프

- 기존 ECharts를 재사용하되 TensorBoard Scalars의 카드 그리드·짧은 tag/제목·작은 toolbar·격자·범례·정확한 hover 값을 참고한다. TensorFlow/학습 코드를 추가하지 않는다.
- `SignalBoard` 공통 컴포넌트를 만들고 기록 신호·확대 inspector·학습 지표에 사용한다. 카드별 확대, 축 초기화, 범례 on/off, pin, 원본/표시 smoothing, 시간/step 축 선택을 제공한다.
- 기본 smoothing은0. smoothing을 켜면 흐린 원본과 명시된 평활선·계수를 함께 표시한다. 결측/에피소드 경계를 연결하지 않는다. 저장/내보내기 원본 값을 변경하지 않는다.
- 같은 관절·같은 단위의 목표/상태만 한 카드에 겹친다. 오차·속도·토크는 각 단위의 카드로 나눈다. 일반 사용자 선택 신호는 원본 단위별로 안전하게 분리한다.
- 공통 cursor와 구간 확대를 유지한다. cursor 이동 때문에 전체 series/차트를 매번 재생성하지 않게 데이터/옵션/마커 업데이트를 분리한다.
- 선택 시점의 수치는 loaded series의 실제 표본과 필요 시 snapshot을 구분한다. 조회 중을 미수집처럼 표시하지 않고, 다른 시각의 값을 현재 값으로 혼동시키지 않는다.

### 5. 신호를 이해하고 찾기

- `구동 추종 / 몸체 움직임 / 접촉 / 정책 반응 / 직접 선택` 목적별 보기. 실제 신호가 있는 목적만 활성화한다.
- 관절을 선택하면 위치·목표·오차 등을 함께 고른다. 기본2–3카드로 시작하고 전체68개 목록은 추가 선택에서 연다.
- 검토된 한국어 별칭·카테고리·단위·한 줄 설명으로 검색한다. `높이`는 `세계 기준 몸체 수직 위치`로 연결한다. quaternion 원본은 `자세/기울기 원본`으로 찾되 임의 Euler 파생값을 만들지 않는다.
- 미수집 토크는 검색 실패와 구별한다. sensor/sim/estimated/command/derived 출처를 표시한다.
- 정책/실행/환경 전환 때 선택·cursor·범위를 검증하고 이전 실행의 데이터를 남기지 않는다.

### 6. 구간과 내보내기

- 관심 구간·현재 시각 전후 보기·다른 실행 비교 유지.
- 신호/그림 export에 명시한 start/end step 범위를 적용한다. UI에서 전체 에피소드와 선택 구간을 구분한다.
- CSV/JSON에 원본 시각·단위/신호 명세·출처를 남기며 기존 전체 export 호환을 보존한다. SVG/PDF/PNG는 선택 범위와 축/단위가 분명해야 한다.

## 참고 구현과 채택 경계

- TensorBoard 공식 Scalars: https://www.tensorflow.org/tensorboard/scalars_and_keras — 카드·grid·범례·smoothing·축 선택의 사용 흐름. 수치 처리 의미를 명시하며 UI만 비슷하게 만든다고 TensorBoard 원본 앱을 내장했다고 표현하지 않는다.
- Foxglove SO101 예제: https://github.com/foxglove/foxglove-sdk/tree/main/python/foxglove-sdk-examples/so101-visualization — 관절/프레임/시각의 명세와 linked views. 하드웨어 제어 코드는 가져오지 않는다.
- Haltere recorder: https://github.com/skulitom/haltere/blob/main/haltere/liftoff/recorder.py — 실행 상태와 출력·영상 동시 확인 및 수집/렌더 분리. 생물학적 뇌 애니메이션은 기본 화면에 추가하지 않는다.
- Rerun0.39 SDK/WebViewer: 기존 모델·카메라·selection event를 재사용한다. orange selection은 설치 버전에서 증분 component update/공식 지원을 먼저 검증하고 대형 RRD 재로딩을 피한다.

## 구현 순서·산출물·통과 기준

1. 계획/검토: 이 파일과 V4_CRITICAL_REVIEW.md 작성. V3 소스/문서 백업. 필요 API와 고정 SDK의 실제 동작 확인.
2. 분석 데이터 계약: 의미/별칭/단위/quantity/preset 메타데이터와 시간 범위 export. 원본 수치·행·policy hash 불변 검사.
3. graph core: 데이터와 cursor 갱신 분리, overlay/unit grouping, smoothing 함수·정확한 값 표기, SignalBoard 카드와 툴바. 계산 검증 및 기존 export 검사.
4. layout: sidebar와 정책 selector, 공통 색상, 동등한3D/영상, 한 source selector, 공통 timeline.
5.3D inspector: 선택 증분 강조, 같은 selectedJoint로 데이터 query/표시, 확대 workspace와 재생 제어·카메라. 같은 장면의 반복 확대/복귀·재생 상태 검사.
6. 통합 검토: 실제7895/19098/Cartpole을 이용해 존재/미수집/task 차이를 확인. 1440/1600/1024/768/390px, focus/Escape, 확대 화면에서 그래프까지 스크롤 없이 도달하는지 검사.
7. 정확성/성능: 단위가 다른 overlay 방지, smoothing0=원본, sparse/missing 처리, export 범위, orange 재질 복구, 반복 뷰어 mount/해제·RAM·active 재생 시 반응을 점검. 로봇 통신 성능으로 과장하지 않는다.
8. 인계: 실제 화면·검증 보고·간단 가이드 갱신. 검증 서버 정리 후 사용자용 managed 로컬 서버를 다시 실행한다.

## 완료 범위

이번 완료는 실제 기록 분석의 사용성 개선이다. 실물 로봇 통신·센서 측정·연속 live adapter를 이미 구현한 것처럼 표시하지 않는다. 모든 조작은 분석/표시/앱 내부 기록에 한정된다.

## 추가 참고: OptiTrack Motion Lab (2026-10-27)

사용자가 추가한 https://www.instagram.com/reels/Dd37uLwRsxt/ 의 공개 글과 실제 영상6시점을 확인했다. 약17초 화면은 `Motion overview / Gait analysis / Spatial tracking`으로 목적을 나누고, 큰3D와 하단 body speed/height/heading/distance, body state vector, rigid-body tracking 상태, body fit error, 속도/자세 그래프를 함께 보여준다. 전체 서비스 코드 공개 여부는 영상만으로 확인되지 않았다.

- 채택: 큰 장면 옆의 즉시 수치, 목적별 신호 보기, 단위와 표본 시각, 누락 상태 구분. 이번 확대 inspector와 목적별 SignalBoard에 적용한다.
- 장비가 필요한 별도 항목: 광학 마커·rigid body의 추적 유효성, 외부 기준 자세와 로봇 추정 자세의 차이, NatNet 노출/전송/수신 시각. 실제 데이터 수신원이 생기면 해당 스키마/adapter로 추가한다. 현재 자료에 없는 오차·120Hz·sub10ms·마커 정밀도 수치를 생성하지 않는다.
- 이는 MuJoCo의 자동 내장 UI가 아니라 OptiTrack/Motive 외부 측정 데이터를 NatNet으로 시각화하는 사례다. 전역 위치·자세는 관절 엔코더만으로 제공되는 정보와 다르다. 그림의 fit residual도 로봇 전체의 절대 정확도를 보장하는 수치로 취급하지 않는다.
- 공식 구조 확인: https://docs.optitrack.com/developer-tools/natnet-sdk ; https://docs.optitrack.com/developer-tools/natnet-sdk/latency-measurements . SDK는 live/recorded motion-capture streaming을 지원하고 타임스탬프 기반 latency를 구분한다. 별도 장비 없는 로컬 기록 재생의 화면 렌더 지연과 섞지 않는다.

공개 글·프레임 근거는 연구 폴더 `instagram-refs/Dd37uLwRsxt-review.json` 및 해당 PNG에 보관했다. 이번에 OptiTrack 연결 기능을 구현했다는 의미는 아니다.
