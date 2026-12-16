# V4 실제 검증 · 2026-10-27

현재 범위는 로컬의 실제 RL 기록 분석이다. 새로운 정책/학습/물리 시뮬레이션/실물 로봇을 실행하지 않았다. [구현 플랜](V4_IMPLEMENTATION_PLAN.md)을 작성하고 [사전·사후 검토](V4_CRITICAL_REVIEW.md)로 화면과 데이터 의미를 보완했다.

## 확인한 동작

- 실제7895사례에서 접는 sidebar의 상태 저장과 상단 정책 선택, 목적별2–3카드, `높이` 별칭 검색, 토크 미수집 구분.
- 목표/위치의 같은 단위 overlay와 별도 오차 카드. 시간/step축, 범례선 숨김, 핀 고정, 확대, 축 초기화, 원본+표시용 EMA. EMA0원본 보존·결측 reset·서로 다른 단위/관절의 overlay 방지 계산 검사.
- 같은 실제9cm기록의 좌우3D/영상 공간 **641×360.56px씩**(1600px 브라우저). MuJoCo/Isaac선택 후에도 영상 공간은 하나다. 미수집Isaac영상과 클립 밖 시점은 구분한다.
- 실제 Chromium 마우스로3D관절을 선택해 옆 inspector를 열었다. 주황색 픽셀은 선택 시1,611개/해제 시0개였으며 원래 재질로 돌아왔다. 이것은 해당 테스트 시야의 픽셀 비교로, 모든 자산/조명의 시인성을 보장하는 점수는 아니다.
- 같은 canvas를3회 확대·복귀하고 orbit/zoom, 선택 연속 변경, 공통 재생, Escape와 원래 버튼의 focus복귀를 확인했다. 해당 흐름에서 원본 robot RRD요청은1회였다.
- 영상 자체 재생이 공통 cursor를 이동시키며, 수동 시간 변경은 영상 재생을 멈추고 선택 시점을 유지한다. 확대 시 숨겨진 영상은 멈춘다.
- step450의±100구간은 JSON으로 정확히350–550/201원본행을 내려받았다. 원본 값/신호명/명세를 확인했고 표의 원본은 바뀌지 않았다. CSV는 원본 컬럼을 유지하고 JSON은 `signal_specs`와 범위 정보를 포함한다. SVG17,489bytes/PDF19,939bytes를 실제 생성했다.
- 관심 구간 저장/삭제와 실제8cm/9cm실행 비교,800update/796시간기준 학습,32개 원본 보상,19098의 articulation기록, Cartpole의 미수집 상태를 확인했다. 학습 카드에서도 update와 경과 초를 구분한다.
- 1600/1280/1024/768/390px에서 문서 가로 넘침이 없었다.768/390의 확대창과1280×720의 장면/관절창/재생 버튼을 확인했다. 짧은 데스크톱 화면에서는 수치를2줄로 정리해 첫 관절 그래프 전체를 바로 볼 수 있게 했다. 좁은 화면은 내부 스크롤을 사용한다. UI에서 발생한 JS오류와 외부 HTTP요청은0이었다.

## 검사와 증거

- `npm --prefix frontend run build`: TypeScript/Vite빌드. 대형 main chunk 경고는 남아 있다. Rerun/Wasm/로봇 자료는3D선택 시 불러온다.
- `.venv/bin/python -m pytest -q`: 기존24개와 새3개, 총27개 회귀 검사 통과. 최종 결과는 `artifacts/v4-tests.log`에 보관한다. 빌드의 dist재생성이 끝난 뒤 실행한다.
- `node tools/check_analysis_logic.cjs`: 원본·평활·결측·단위·관절·범용 preset·표본 검색 계산 확인.
- `tools/verify_ui_v4.py`: 실제 브라우저 사용 흐름. [결과](../artifacts/v4-browser-report.json), [로그](../artifacts/v4-browser.log).
- 원본 등록 파일38개 SHA256재검사 불일치0: [근거](../artifacts/v4-original-integrity.json). 전체 외부 repository diff검사를 뜻하지 않는다.
- `tools/profile_ui_v4.py`: 같은 PC의 관절 patch와 UI반응. [측정](../artifacts/v4-ui-profile.json). GPU는RTX5080/OpenGL이다. 일시정지/재생의 UI requestAnimationFrame은 약60Hz였다. 이는 실제3D렌더FPS나 센서→화면 종단 지연의 측정값이 아니다.
- 측정 당시15회 warm색상 patch의 loopback API응답 p50약5.41ms/p95약6.28ms, 최대29,813bytes. 브라우저 적용·그림 출력·원격망·로봇 센서 지연은 포함하지 않는다. backend RSS약292MiB는 이 자료를 여럿 조회한 상태의 단일 측정이며 장시간 상한을 보장하지 않는다.

## 실제 화면

- [신호 보드](../artifacts/v4-signals.png) / [3D·영상](../artifacts/v4-replay.png)
- [확대 관절 분석](../artifacts/v4-expanded.png) / [좁은 확대창](../artifacts/v4-expanded-390.png)
- [학습](../artifacts/v4-training.png) / [기존 관절 기록](../artifacts/v4-legacy-telemetry.png)

## 참고한 구조와 남은 경계

TensorBoard카드/범례/축/평활의 사용 흐름을 ECharts로 구현했다. TensorBoard실행기를 내장하거나 정확히 동일한 smoothing알고리즘을 채택한 것은 아니다. Rerun0.39 SDK/WebViewer는 실제 실행 의존성이다. Foxglove의 연결된3D/신호, Haltere의 영상·상태 구분, OptiTrack의 큰 장면·즉시 수치·추적 품질 표시를 참고했다. 전체 stack과 제품 코드를 그대로 가져온 구현은 아니다.

OptiTrack릴의 공개 글과 영상6시점을 확인해 [플랜의 추가 참고 절](V4_IMPLEMENTATION_PLAN.md#추가-참고-optitrack-motion-lab-2026-10-27)에 기록했다. 같은 커스텀 대시보드의 공개 repo는 확인되지 않았다. [공식 NatNet Python/3D샘플](https://docs.optitrack.com/developer-tools/natnet-sdk/natnet-sample-projects)은 확인했다. 외부 mocap의 위치/자세·tracking validity·노출/전송/수신 시각은 실제 수신원이 생길 때 별도 연동한다.

현재 실제 로봇/ROS/NatNet의 연속 수신은 연결하지 않았다.1.5초파일 따라가기를 초저지연 live통신으로 표시하지 않는다.7895실행의 미수집 토크·전체 관측·실행보상·카메라/라이다·Isaac영상은 생성하지 않는다. 장시간/초대용량 기록·모든 브라우저/URDF·실물 clock정합·정식 접근성 감사는 이번 검증 범위 밖이다.
