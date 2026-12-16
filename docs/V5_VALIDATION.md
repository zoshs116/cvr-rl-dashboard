# V5 실제 검증 · 2026-10-28

추가 재점검: 아래 검사는 기능 동작의 근거이며, 사용자가 요청한 가독성과 분석 흐름의 전체 충족을 뜻하지 않는다. 실제 화면을 다시 측정한 결과와 미충족 항목은 [요구사항 재점검](V5_REQUIREMENTS_REAUDIT.md)에 정리했다. 그래프의 첫 화면 배치, 공통 확대 구간, 신호 해석 안내, 센서 품질 분석, 다중 학습 run 비교는 추가 보완이 필요하다.

[계획](V5_IMPLEMENTATION_PLAN.md)과 [비판 검토](V5_CRITICAL_REVIEW.md)를 먼저 작성하고, 실제 화면을 보고 여러 차례 수정했다. 원본 정책/학습 환경이나 실물 로봇을 실행하지 않았다.

## 기능과 실제 근거

| 범위 | 검증 |
|---|---|
| 정책/입출력 | 전역 정책정보/자료연결 버튼 제거.5단계 큰 설명도, 최대6개 역할 요약. 설정/입력 설명을 표와 카드로 제공. 본문/상세에 code/pre 블록 0 |
| 신호 |11개 분류 카탈로그, 실제 수집된 분류만 기본 표시, 접기/검색/3개씩 다음보기. 단위/부위 기반 목표·위치 비교와 분리된 오차 그래프. 비로봇 입력/행동/기타 기본 선택 계산검사 |
| 실제자료 |7895는 원본68+계산8=76채널.19098실기83채널과 별도평가32보상. 서로 다른 체크포인트 값을 하나의시뮬/실물쌍으로 합치지 않음 |
| 파생신호 |속력·회전속력·수직축기울기·앞/뒤/전체normal force합·앞발좌우비율·수직가속도. 결측·0지지력·quaternion부호/정규화·에피소드경계·단위불명/불일치 검사 |
| 작은3D창 | 실제 마우스로 몸통과 관절을 각각 클릭. 주황색 픽셀(몸통 2,250 / 관절 27)과 해제 복구 확인. 선택 목록뿐 아니라 실제geometry picking을 검사 |
| 확대3D | 같은canvas 유지, 몸통/관절별 다른신호, 공통재생·정지, Escape/focus복귀. 해당 분석 흐름의 robotRRD요청1회 |
| 영상 비교 | 두 실제MuJoCo클립과 각 실행의 별도신호. 공통구간재생·정지/시간축, 겹치기/나란히, 사건기준정렬, 파생신호 선택, 전체전후신호 전환. 같은 실행의 다른 클립 선택도 지원 |
| 센서 | 유형·센서ID·환경/에피소드로 실제RRD필터. 원본보기에서TextLog패널 제거, 영상/공간뷰만 표시. 출처/참고역할/해상도/단위/보정유무 표시. 같은canvas로확대. 테스트용PNGdecoder·ID필터 검사 |
| 학습·평가·보상 | 같은접기/그래프, 한국어 핵심설정·설정비교·평가상세, 보상계수/기준. 학습update와경과초를구분. 기존32보상값/일반정책빈상태 유지 |
| 반응형 |1600/1280/1024/768/390px에서정책입출력과신호가로넘침0,모바일탐색/대화상자사용. 정식전체WCAG감사를완료했다는뜻은아님 |

## 실행한 검사

- TypeScript/Vite production빌드 통과. 정책화면의초기index약260KB(gzip약82KB), 실행/학습차트와Rerun은필요할때별도로드한다. 전체첫페이지전송량을뜻하지않는다.
- `pytest -q`:29개 회귀 검사. 기존27개+파생신호/몸통/센서종류·ID/PNG검사2개. [최종로그](../artifacts/v5-tests.log).
- `node tools/check_analysis_logic.cjs`:debiasedEMA·원본·결측reset,단위/관절별overlay경계,비로봇preset,표본검색 확인. [로그](../artifacts/v5-analysis-logic.log).
- `tools/verify_ui_v5.py`:headlessChromium하드웨어OpenGL실제사용흐름. [결과](../artifacts/v5-browser-report.json),[로그](../artifacts/v5-browser.log). JS 오류/API 오류/외부 HTTP 요청 0을통과조건으로삼는다.
- 원본등록파일38개SHA256불일치0: [검사결과](../artifacts/v5-original-integrity.json). 전체외부repository diff는아니다.

## 실제화면

[정책](../artifacts/v5-policy.png) · [입출력](../artifacts/v5-io.png) · [신호](../artifacts/v5-signals.png) · [작은3D선택](../artifacts/v5-inline-selection.png) · [확대](../artifacts/v5-expanded.png) · [영상/신호비교](../artifacts/v5-comparison.png) · [센서](../artifacts/v5-sensors.png) · [학습](../artifacts/v5-training.png) · [모바일](../artifacts/v5-mobile.png).

## 참고한 것을 실제로 반영한 범위

기존7895학습로그로실제TensorBoard2.21을별도포트에열어 legacy/modern Scalars·3run overlay·평활·hover·zoom/fit을직접확인했다. [조사문서](/home/hyeon/policy-inspector-research/V5_TENSORBOARD_UX_REFERENCE.md)에 치수와공식소스위치를기록했다. 임시TensorBoard서버는종료했다.

채택:3열카드,240px차트영역,태그별접기,같은신호의여러실행색상,연한원본+debiasedEMA,확대/축복귀/정확한값. 학습지표의작은값은과학표기로보존한다. TensorBoard의상시큰run표는기본화면의밀도를높여hover/확대방식으로대체했다. ECharts로구현했으며TensorBoard앱을내장하지않았다.

Foxglove의SDK/연결된패널과이전에제공된PAROL6/Foxglove·Haltere·OptiTrack사례는 영상/신호분리,큰장면,선택/시각/수집상태의근거로참고했다. 현Foxglove전체제품을유지중인공개앱코드로취급하지않았다. Rerun0.39SDK/WebViewer는실제내장하며해당버전의공식API를사용한다.

## 검증한범위와한계

실물 실시간 수신·Go2/카메라 네트워크·종단 지연·센서 정밀도는 미구현/미검증이다. 공통기반은 [LIVE_SOURCE_CONTRACT.md](LIVE_SOURCE_CONTRACT.md)에기록했다. 현재 연결된 카메라/깊이 데이터는 없고 높이 맵은 별도 참고 자료이다. 원본에 없는 정책 입력·토크·보상·추정 오차는 생성하지 않는다. 사건비교는시점정렬을돕고자동원인판정이나전체성공률추정으로취급하지않는다.

현재실제샘플과테스트fixture로검증했으며모든로봇·브라우저·장시간/초대용량로그를입증하지는않는다. 원본상태·메시·영상의품질한계도그대로존재한다. 화면이쉬워졌다고실물통신과물리예측이자동으로완성되는것은아니다.

최종 좁은 화면 점검: 1280×720에서도 몸통 선택창의 첫 135px 그래프 전체가 panel 영역 안에 들어왔다. [결과](../artifacts/v5-final-focus.json), [화면](../artifacts/v5-expanded-small.png).
