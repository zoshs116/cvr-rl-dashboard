# V6 실제 검증

2026-10-28. [계획](V6_IMPLEMENTATION_PLAN.md) 작성 → 실제 구현 → [화면 비판·보완](V6_CRITICAL_REVIEW.md) → 최종 검사를 진행했다. 원본 정책·학습 프로젝트나 실물 로봇을 실행/수정하지 않았다. 저장된 자료와 별도 테스트 fixture로 검사했다.

## 확인한 동작

| 범위 | 실제 근거 |
|---|---|
| 첫 화면 | 1280×720에서 첫 차트 y442.03px,487×280px. 이전V5의 y719.09px에서 올라와 실제 곡선이 첫 화면에 보임 |
| 범용 분석 진입 | 실제 채널에 맞는 질문 묶음, 직접 최대12개 선택, 전체11개 분류를 필요할 때 로드. 없는 토크를0그래프로 만들지 않음 |
| 시점·구간·기준 | 시각/step·그래프·이벤트 이동. 같은 구간·현재선·기준선·현재/기준/차이·실제 극값과 발생 시각 |
| 원본 통계 | 별도API에서 전체 원본을 사용. 테스트의3001표본과 화면 축소32표본을 구분. 결측·빈 구간·시각 경계 검사 |
| 실제 예시 | 9cm case76,8.40–8.58초의10표본. 앞발 합126.8771→260.0917N, 수직속도−0.5402→+0.1608m/s. 원본값·극값 이동·CSV10행 일치 |
| 공통 확대 | 실제 Alt+휠 조작으로 열린 모든 그래프 범위 갱신. 더블클릭 복귀. 세로축은 구간 안 원본·평활 값 모두 포함 |
| 시각선 유지 | 1열↔2열 변경 후 실제canvas의 주황 시각선222픽셀 확인. 기준선·단위·hover 원본/평활/step 구분 |
| 구간 재생 | 8.40–8.58초 선택 후 범위 마지막step429에서 정지함을 브라우저에서 확인 |
| 3D·영상 | 선택 클립 범위가 그래프에 전달됨. 두 패널 같은 폭. 부위 변경으로 질문 묶음 갱신. 동일canvas 확대·재생·몸통/관절 강조. 해당 흐름의 robotRRD요청1회 |
| 작은 확대창 | 1280×720의 첫 신호 차트 y468.56+135px, 옆 패널 끝605.95px 안에 들어옴. 저장한 실제 화면에서 확인 |
| A/B 비교 | 두 실제클립과 별도 실행 신호. 겹치기/나란히, 공유 확대. EMA는 전체 입력에서 먼저 계산하고 구간만 표시 |
| 실제 센서 | 참고 고도맵254/273유효(93.04%)·결측19개·관측 셀 분포·관측 횟수. 시간/sequence/clock 미기록은 미기록으로 유지. 같은canvas 확대 |
| 센서 규칙 | 테스트에서 음수 고도/검정 RGB/원점 점군 보존,scan 범위·depth invalid·m/cm/mm 단위·clock 불일치·중복/역행·sequence 누락·메모리 한도 검사 |
| 기존 범위 | 읽기 쉬운 정책/입출력/학습 설정·평가, 저장된 실기83채널과 일반 정책의 자료 부족 상태 유지 |
| 반응형 |1600/1280/1024/768/390px에서 신호/센서 페이지 가로 넘침0. 전체WCAG 감사 완료를 뜻하지 않음 |

## 실행 결과

- TypeScript+Vite production build 통과: [빌드 로그](../artifacts/v6-build.log).
- pytest **34개 통과**, 기존TestClient의httpx deprecation 경고1건: [검사 로그](../artifacts/v6-tests.log).
- 표시 계산 검사 통과: 원본/EMA·결측·단위/관절·질문 capability·clip/공통 구간·원본 급변을 포함한 세로축 범위: [계산 로그](../artifacts/v6-analysis-logic.log).
- 실제Chromium 사용 흐름8묶음 통과: [브라우저 결과](../artifacts/v6-browser-report.json), [로그](../artifacts/v6-browser.log). 페이지 오류/API 오류/외부HTTP요청0.
- 외부 원본38개 고유경로(등록59건)의SHA256불일치0: [해시 결과](../artifacts/v6-original-integrity.json). 전체 원본repository diff를 수행했다는 뜻은 아니다.

초기 점검에서 발견한 로더 호환·작은 창 잘림·시각선/세로축/범위 경계 문제는 수정 후 관련 검사를 반복했다. 초기 `v6-first-*`, `v6-second-*`, `v6-failure.png`는 최종 상태의 증거가 아니다.

## 최종 실제 화면

[1280×720 첫 신호 화면](../artifacts/v6-signals-1280.png) · [구간 분석](../artifacts/v6-focused-signals.png) · [원본 수치 비교](../artifacts/v6-readout.png) · [3D·영상](../artifacts/v6-replay.png) · [확대](../artifacts/v6-expanded.png) · [작은 확대창](../artifacts/v6-expanded-1280.png) · [센서 품질](../artifacts/v6-sensors.png) · [학습](../artifacts/v6-training.png) · [모바일](../artifacts/v6-mobile.png).

## 레퍼런스 반영

- [TensorBoard](https://www.tensorflow.org/tensorboard/scalars_and_keras)와 이전 실제설치2.21 조사: 그래프 중심 배치, 원본/평활·수치 hover, 큰 카드와 확대. 앱은React/ECharts이며TensorBoard를 그대로 내장하거나 같은 스택이라고 주장하지 않는다.
- [Foxglove Plot](https://docs.foxglove.dev/docs/visualization/panels/plot): timestamp 기반 공통 구간, 재생 시점과 수치 탐색. 공개SDK/사용 흐름 참고와 상용앱 구현 코드를 구분한다.
- [Rerun](https://rerun.io/docs/concepts/visualization/blueprints): 실제SDK/WebViewer0.39를 유지한 공간 뷰·선택·시간 연결. 최신0.40문서의 새API를 사용했다고 가정하지 않는다.

## 한계

- 실물SDK/ROS/카메라 실시간 수신·시계 변환·실제 지연/프레임률/센서 정확도는 미구현 또는 미검증이다.
- 현재실제 RGB/depth/동적 라이다 원본이 없어 해당 품질 규칙은 테스트fixture로 검증했다. 실제로 연결돼 있는 센서는 별도 참고 고도맵1프레임이다.
- 센서 품질 파일은64MiB 예산,NPZ 안의 숫자NPY1.0/2.0헤더를 검사한다. 장시간/초대형 로그의 인덱스·표시 성능 검증은 별도다.
- 그래프 조회는 최대10000표본의극값 보존 축소가 적용될 수 있다. 원본 통계와내보내기는전체선택자료를 사용하지만, 초대형기록의zoom별재조회/다중해상도색인은구현하지않았다.
- 질문묶음은수집능력과명세기반의조회도움이며실패원인·정상기준을자동확정하지않는다. 영상만으로신호를복원하지않는다.
- 다중학습run의TensorBoard식통합선택·독립학습seed통계·자동비교조건검사는이번범위에포함하지않았다. 실행A/B비교는기존대로제공한다.
