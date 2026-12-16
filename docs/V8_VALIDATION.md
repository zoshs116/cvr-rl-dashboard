# V8 검증 결과

2026-10-28. [계획](V8_IMPLEMENTATION_PLAN.md) → 구현 → [실화면 비판과 보완](V8_CRITICAL_REVIEW.md) → 최종검사. 사용자요청에따라새 MuJoCo실행·녹화를수행했으며 원본가중치·설정·학습프로젝트는보존했다. 새학습/실물구동은하지않았다.

## 앱 검증

- TypeScript+Vite production build 통과: [로그](../artifacts/v8-build.log).
- pytest40개통과, 기존TestClient deprecation경고1건: [로그](../artifacts/v8-tests.log). 새검사:0/null/NaN/Inf/빈열/파생/boolean, env·episode구분, native높이계약.
- Node계산7묶음통과: [로그](../artifacts/v8-analysis-logic.log). 기존EMA·결측·단위·구간·극값·13주제에더해기준미지정표시/0,로봇매핑외실제오차·토크연결을검사했다.
- 새최종본의실제Chromium동선4묶음통과: [결과](../artifacts/v8-browser-report.json), [로그](../artifacts/v8-browser.log). 오류/API오류0.1600/1280/1024/768/390px가로넘침0.
- 기존7895/19098/Cartpole의Chromium회귀4묶음통과: [로그](../artifacts/v8-v7-regression.log). 확대전후같은분석DOM/canvas,구간·EMA·기준,센서참고출처,학습·평가유지.

브라우저에서기준점미지정과가속도첫표본결측을실제재현했다. 전체구간복귀,4개관절그래프,영상선택시각10초유지→클립2.5초,중첩확대,성공/실패영상및같은접촉사건정렬,센서완전로딩·재생·선택실행공유,학습지표선택이실제카드에반영됨을확인했다.

## 새 실행·녹화의진위와보존

정확한connected120checkpoint SHA는`323bb43fc4a7dfd35141bdcba9299fcd5bf1f72e1b5b530721a0817c0533f907`이다. A ONNX와FRfit100·R40·연결보정망을모두사용했다. [후보/실행ID](../artifacts/v8-final-policy.json), [실행계약과출처hash](../data/captures/final120-20261028/PLAN.json), [새결과](../data/captures/final120-20261028/RESULT.json).

- CPU보정망과저장GPU출력동일입력대조의최대차`2.98e-8`,허용`2e-6`이하. CPU/GPU전체궤적동일성주장은아니다.
- 성공case2/실패case1의초기8프레임물리상태는기존감사자료와exact일치. 새결과를원래Aligned/SequenceLedger로재판정했다.
- 앱소유읽기전용telemetry bridge와원래bridge를두실행각1250tick전체대조. 상태·기계상태·547입력·원래action·H/R/extra·최종action·보정특징/이력·handoff모두최대차0. [로그](../artifacts/v8-parity.log), [원래bridge대조결과](../artifacts/final120-original-bridge-parity/RESULT.json).
- 등록외부원본59건/38고유파일SHA불일치0. 새실행외부의존14개도불일치0: [검증](../artifacts/v8-original-integrity.json). 원본프로젝트전체diff를했다는뜻은아니다.
- 실제입력/토크의NPZ→Parquet표본과격자복원/시각매핑을검사하고,4개영상의모든프레임을해독했다.1280×720,50fps,클립301프레임×2/전체1250프레임×2. [검증](../artifacts/v8-capture-validation.json), [로그](../artifacts/v8-capture-validation.log).

렌더러로그의기존EGL/OpenGL경고는보존했다. 실제완성영상은전체해독·형상·프레임수검사와브라우저재생/시각일치·화면검토로확인했다. physics를다시돌린임의영상이아니라새실행의자세로별도mjData에서렌더했다.

## 저장 자료·한계

실행각1250표본/746원본테이블채널+8계산채널,273격자1250프레임,전체원본/보정망입력NPZ,2개영상,실제학습120업데이트를등록했다. 구체적인사용법과시각/포화/힘해석경계는[가이드](V8_USAGE_GUIDE.md)를따른다.

선택사례는전체시작성공률이아니다. 첫단성공과다단전체성공을구분한다. 실물실시간수신·world격자정합·실행보상·전기전력계측·모든내부특징의한국어시각화·전체접근성/장기대용량부하는이번완료범위가아니다.
