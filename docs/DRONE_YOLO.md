# 드론 · YOLO 시연 기록

왼쪽 **드론 → YOLO · 사람 감지·정지·재개** 페이지에서 연다. 기존 Gazebo 사각형 비행 페이지와 Go2 자료는 유지했다.

- 신호 탭: 같은 시각의 회색 3D 장면, 기록된 프로펠러 회전, 영상, 84개 신호. ‘Gazebo 영상 선택’에서 YOLO 박스·외부 시점·전방 RGB·후방 RGB·후방 깊이 표시 영상으로 전환한다.
- 센서 탭: 전방/후방 RGB·YOLO 박스 프레임, 미터 단위 float32 원본 깊이, 그 깊이에서 계산한 세계 좌표 점군. RGB는 1Hz, 깊이·점군은 최대 5Hz로 저장하며 실제 간격은 품질 패널에서 확인한다.
- 시간축: 사람 감지/재개 북마크, 이륙·호버·경유점·착륙 이벤트. 초기 시점은 사람 감지 후 5초이며 영상에서 사람 박스가 보인다.
- 신호: IMU 가속도/자이로, 기압, EKF2 위치/속도/고도, 비전 오도메트리/분산, GPS/비전 융합 여부, 목표/오차, 정규화 모터 명령, 시동/모드/착륙, 감지 확률/박스 비율/추론 시간/정지 사유, 시뮬 배터리.

PX4 로그의 목표점은 로그 시점에서 0.15초 이상 지나면 결측으로 둔다. 별도 `offboard/goal/*`은 비행 코드가 기록한 명령 상태이며 PX4 수신 확인과 구분한다. 사람의 3D 위치는 정적 사람 모델에 성공 응답을 받은 Gazebo 장면 명령이다. 기체/프로펠러 자세는 Gazebo 상태 기록이다.

이 실행은 전방 YOLO11n 인식과 후방 RTAB-Map RGB-D 오도메트리, PX4 EKF2/Offboard 제어의 조합이다. RL 보상·학습 정책은 해당하지 않는다. 실물 비행·라이다·측정 RPM/토크는 포함하지 않는다. 외부 Gazebo 화면은 수신한 시뮬 시각에 연결하며 GUI 렌더 지연은 측정하지 않았다. 원본 카메라 영상에는 센서 header 시각을 사용했다.

## 데이터와 기존 구조

원본 실행: `/home/hyeon/drone_yolo_ws/runs/20261106_020653`. 등록 자료: `data/sessions/gazebo-yolo-20261106/`. `dashboard.json`에 페이지/제어기/실행 ID와 바로가기, `preparation.json`에 변환 요약, `qa/browser-check.json`과 PNG에 브라우저 검증 결과가 있다.

기존 `controller.json → import_controller → session.json → import_session → workspace_tree` 경로를 재사용했다. 소스 코드와 YOLO 가중치를 SHA256으로 묶고, 영상별 실제 프레임 시각과 센서 원본 경로를 연결했다. 일반 session import에 센서 프레임 연결을 추가했고, 공통 3D 장면에는 위치/자세 신호로 움직이는 메시를 지원했다. 보정된 깊이의 2D 뷰는 pinhole의 이미지 평면을 기준으로 표시한다.

## 다시 수집하고 등록

```bash
bash /home/hyeon/drone_yolo_ws/demo.sh run --capture
# 비행/검증과 capture/capture.json 저장을 마친 뒤
bash /home/hyeon/drone_yolo_ws/demo.sh stop
cd /home/hyeon/policy-inspector
/home/hyeon/drone_tutorial/.px4_venv/bin/python tools/prepare_yolo_flight.py \
  /home/hyeon/drone_yolo_ws/runs/<실행폴더> data/sessions/<새자료폴더>
.venv/bin/python tools/import_yolo_session.py data/sessions/<새자료폴더>
.venv/bin/python tools/check_yolo_dashboard.py data/sessions/<새자료폴더>
```

완료한 비행 검증 8개 통과. 영상 5종/공유 재생/감지 이벤트/센서 3종/센서 재생/HTTP·페이지 오류 검사를 통과했다. 관련 Gazebo·센서·3D 회귀 검사 18개 통과. 원본 깊이의 빈 화면은 pinhole 바깥을 기준으로 지정한 뷰가 원인이었으며, 기준을 이미지 평면으로 수정한 후 실제 화면으로 재확인했다.
