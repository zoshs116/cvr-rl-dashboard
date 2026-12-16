# V9 교체·정합·녹화 검증

이전 버전의 검사 이력이다. 이후 사용자가 실제 동작과 재생 범위 문제를 지적해 [V11에서 사례를 재선정하고 범위를 통일](V11_USAGE_AND_VALIDATION.md)했다. V9의 짧은 회복 진단은 충분한 안정 시연을, 자세 이탈은 실제 낙상을 보증하지 않았다.

2026-10-28. [계획](V9_RECORDING_REPLACEMENT_PLAN.md)을쓴뒤사용자확정조건(실제한단차+하부평지/센서맵·URDF겹치기)을반영했다. 기존7895촬영소스/성공기준을읽고최종정책의다른새실행2개를골라검증했다.

## 비판과 수정

- 이전case2/1은3단맵첫단의엄격회복결과였고능동순차하강·촬영스타일을충분히확인하지않았다. 기존영상을단1이라고재명명하지않고새단1맵에서재실행했다.
- 동일모델의순차지지/실제반대발이지40ms와회복보존을확인했다. 최초충격이없거나몸전체가정지했다고과장하지않았다. 실패는‘양발지지실패·자세이탈’이며낙상flag는false다.
- 실제입력격자의상대높이를그대로world에올리지않았다. 입력계산pose·heading·최고높이를읽기전용으로저장해검산한world XYZ를사용한다.
- 센서뷰와자세뷰가같은URDF/pose/terrain로깅함수를공유한다. 격자만큼그럴듯하게그린다른로봇/맵을추가하지않았다.
- actualinput/별도참고자료설명을구별하고world정합이없는기존Point-LIO참고맵은계속별도표시한다.
- 촬영소스의정확한회색/흰배경·FL주황/FR파랑·탑뷰·동작자막·50/25fpsVP9를사용했다. 실패자막은실제지지/자세상태와맞추고성공뒤0.5초보존까지포함한다.
- 영상의배속선택시관심시각을유지한다. 센서확대창의530px고정canvas가빈공간을만드는것을실화면에서발견해전체높이를사용하도록고쳤다.

## 실제 검사

| 검사 | 결과와근거 |
|---|---|
| 새실행 | 성공FR case44/실패FR case13,각1000tick. [실행결과](../data/captures/single-drop-v9-20261028/RESULT.json), [카탈로그](../artifacts/v9-final-recordings.json) |
| 원래동작보존 | 원래bridge로같은seed를다시실행해두실행전체1000tick의상태·547obs·action·H/R/extra·이력·handoff최대차0. [대조](../artifacts/v9-original-bridge-parity/RESULT.json), [로그](../artifacts/v9-parity.log) |
| 기존자료재현 | 각초기8프레임물리상태는원래검증n64자료와최대차0. 성공/실패를새원본에기존검증함수로재판정 |
| 모든센서프레임 |2000프레임모두NPZ273상대입력=실제547입력slice/5 exact. world높이복원후입력최대차7.46e-9이하,입력pose로재계산한worldXY최대차2.79e-7m이하. [검사](../artifacts/v9-capture-validation.json) |
| 동일URDF·장면 | URDF바이트가같고센서RRD에robot/base_pose·joint·upper_tread·lower_floor·sensorpoints가모두존재. 같은모델/맵의실제step을공유 |
| 영상4개 | 모든프레임전체해독.1280×720,성공115프레임/실패210프레임,50fps및25fps,normal/slow동일원본frame_times. 원본torque/pose/547input/격자대조. [검사로그](../artifacts/v9-capture-validation.log) |
| 외부소스 | 새실행외부16개출처hash불일치0. 등록외부59건/고유38개도보존. [원본보존](../artifacts/v9-original-integrity.json) |
| 빌드 | TypeScript+Vite production통과. [로그](../artifacts/v9-build.log) |
| 테스트 | pytest42개통과. 기존TestClient deprecation경고1건. 좌표/높이정합검사와실제RRD장면포함/잘못된frame거부검사포함. [로그](../artifacts/v9-tests.log) |
| 표시계산 | 기존7묶음통과:EMA·결측·단위·범위·13주제·숫자상태·관절매핑. [로그](../artifacts/v9-analysis-logic.log) |
| 새브라우저 | 영상배속/시각보존,확대관절/토크,센서world맵·URDF·격자/확대·재생,실패실행선택,사건정렬비교,학습120유지. JS/API/외부HTTP오류0.1600~390px가로넘침0. [결과](../artifacts/v9-browser-report.json) |
| 기존브라우저 |7895/19098/Cartpole회귀4묶음통과. [로그](../artifacts/v9-v7-regression.log) |

새영상/센서를실화면으로보고보완했다: [성공](../artifacts/v9-success.png), [실패](../artifacts/v9-failure.png), [센서정합](../artifacts/v9-sensor-overlay-success.png), [센서확대](../artifacts/v9-sensor-expanded.png), [실행비교](../artifacts/v9-comparison.png).

## 보존·한계

기존두실행은카탈로그에서만교체하고파일/metadata백업을보존했다. 가중치·원본환경·학습코드·실물연결은수정/구동하지않았다. 추가망의원래current2gate는유지하므로단1에서는H/R/extra가0이며이식생략과다르다.

격자world정합은원래알려진지형관측함수와캐시기준을재현한다. 실제LiDAR정확도·접촉점미끄럼·0충격·완전정지·실물지연을입증한것은아니다.20ms표본의무동시무하중확인과2ms접촉피크를구분한다. 선택2개는전체성공률이아니다.
