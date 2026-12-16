# V17 구현과 검증

2026-10-29. 실물 Go2에는 연결하지 않았다. 구현·로컬 전송 검증과 실물 검증을 구분한다.

## 채택 구조와 실제 사례

**기존 Rerun SDK/WebViewer0.39 + 읽기 전용 ROS2 어댑터 + 제한된 최근 버퍼 + 기존 신호 그래프**를 채택했다. 자체3D 엔진이나 새 제어 프레임워크는 도입하지 않았다.

- [DimOS 실제 Go2](https://github.com/dimensionalOS/dimos/blob/main/docs/platforms/quadruped/go2/index.md)와 [Rerun native/web 표시](https://github.com/dimensionalOS/dimos/blob/main/docs/usage/visualization.md): 실제 Go2 센서/상태를 웹에서 보는 구현 사례다. 제어/에이전트 코드를 가져오지 않고 정적 자산과 동적 상태의 분리, 기존 뷰어 재사용을 참고했다.
- [Go2 ROS2 SDK](https://github.com/abizovnuralem/go2_ros2_sdk): 비공식 Go2 ROS2 센서와 Foxglove 연결 사례. 현재 로봇 드라이버를 교체하거나 이 패키지를 자동 설치하지 않았다.
- [Go2 MuJoCo→Foxglove](https://github.com/unibo-dslab-projects/KivrakAli-internship): Go2 장면과 ROS2 신호의 통합 표시 사례이며 실물 사례로 계산하지 않았다.
- [Rerun ROS node 공식 예제](https://rerun.io/examples/robotics/ros_node): pose/image/scan/pointcloud/velocity를 ROS2 구독으로 보내는 공개 코드 구조. 예제 자체는 최소 시뮬 예제이며 이 앱의 Go2 연동 완성품이 아니다.
- [Rewire 예시](https://rewire.run/examples)는 동작 레퍼런스다. 재사용 라이선스와 현재 SDK 버전 호환을 확정하지 못해 설치·통합하지 않았다.

사례는 원하는3D·카메라·점군·신호 표시의 기술적 가능성을 보여준다. 정책 구조·기록·학습/평가 갤러리까지 동일한 완성품을 발견했다는 뜻은 아니다. 그 연결과 한국어 UI는 이 앱에 구현했다.

## 구현된 것

- `backend/live.py`: 별도 source 설정, LowState/표준 메시지 수신 경계, 원본 시각·producer/sequence 보존, 상대 자세/odom 구분, Rerun binary WebSocket, 관절 증분 재질 강조, 정지/지연 상태, 최근 JSON 저장.
- `collector/live_mapping.py`, `collector/ros2_live.py`: 모터 순서 검증, quaternion 변환, JointState 이름 매핑, IMU·Odom·TF·카메라·점군·선택 정책 JSON. ROS2 구독만 사용한다.
- 프론트엔드 실시간 탭: 부위 선택/주황 강조, 큰3D와 그래프, 수신/화면 정지 구분, 추가 수신 신호 선택, 같은 canvas 확대, 위치에 맞춘 카메라 초기화, 원본 clock와 수신 상태.
- `backend/figures.py`, `tools/add_figure.py`: 실제 신호/명시된 성공 횟수/PNG 그림 등록과 출처, 원본 JSON, PNG/SVG/PDF 저장. 학습·평가 첫 탭이 정리 그래프다.

보완 검토에서 전체URDF 재전송을 피했고, BinaryStream을 항상 drain한다. 개별 RRD 메시지를 각각 전송하며 여러 메시지를 단일 RRD 파일로 잘못 합치지 않는다. 이미지 형식을 명시해 인코딩 자료가 누락되지 않게 했다. 큐 과부하에는 오래된 입력을 제거하고, 수집기 producer가 바뀌면 새로운 sequence를 받는다. 대시보드 세션 재시작은 클라이언트 그래프 버퍼를 비워 이전 수신과 섞이지 않게 한다. URDF 내부 TF를 중복 덮어쓰지 않는다.

동시 활성 source2개, 설정32개, 원본 스칼라 버퍼16MiB, Rerun 전송 대기48MiB/128묶음, 센서 프레임8MiB 등의 상한을 둔다. 브라우저 Rerun 메모리 목표 한도는384MB다. GPU 메모리와 전체 프로세스 사용량까지 이 숫자로 보장하는 것은 아니다. WebSocket용 wsproto를 명시 의존성으로 추가해 실제 uvicorn 전송도 확인했다.

## 들어 있는 실제 자료

- 정책: `8d619640cc193b9110cb` 최종 연결 PPO120.
- 실물 준비 설정: `b0b0c3a133aa47df82d0` / **Go2 · ROS2 상태 수신**. 정지 상태, 모터 매핑 미확인. 실제 로봇 자료를 표시하지 않는다.
- 저장 그림: `92f9be3e43c44dd3ac72` 성공/낙상 앞발 접촉, `794a5cca6fed494da919` 실제120업데이트 평균 보상.
- 성공/실패 원본 실행·영상·센서 구간은 교체하지 않았다. 임시 전송 시험 source는 ‘기록 기반 전송 검사 · 실물 아님’으로 표시하고 시험 후 삭제한다.

## 확인 방법과 결과

- **최종 결과: Python57개 통과, 새 브라우저5항목과 기존 관절 선택4항목 통과. 브라우저 JS/API 오류0.** 시스템 ROS2 LowState·카메라·점군 전송도 통과했다. 발행191회 중 발견 대기 뒤 상태124표본을 수신했고 대조 관절값의 float32 오차는 약6.3×10⁻⁹rad였다. 수집기 오류/큐 생략은0이었다. 전송 대기 packet을 제한 때문에 제거한 수는57이며, 현재 붙어 있는 뷰어의 수신 누락률을 뜻하지 않는다.
- Python 전체 검사: `artifacts/v17-tests.log`. FastAPI TestClient의 의존성 폐기 예정 안내1건은 기능 실패가 아니다.
- 실제 브라우저: `tools/verify_ui_v17.py`, `artifacts/v17-browser-report.json`. 갤러리 첫 진입·실제 그림 확대·모바일 폭, 기존 실제 시뮬 q/pose/높이점/영상 프레임의 live 전송, 3D 실표시·주황 강조·관절 그래프·카메라 맞춤, 화면 정지와 수신 계속, 동일 canvas 확대, 정지 후 원본 clock JSON 내보내기를 검사한다.
- 실제 ROS2 프로세스: `tools/verify_ros2_v17.py`, `artifacts/v17-ros2-validation.json`. **ROS_LOCALHOST_ONLY=1, domain231**에서만 시험 publisher를 만든다. 저장 시뮬 표본을 실제 Go2 LowState/센서 ROS2 메시지로 전송하고, 별도 수신기 프로세스와 API 결과를 대조한다. 로봇 명령 토픽은 발행하지 않는다.
- 기존 관절 선택 회귀: `tools/verify_selection_v16.py`의 기존4개 픽셀/부위/취소/확대 검사를 유지한다.
- 외부 연구 원본16파일의 hash 일치, 기존 정책5개/실행15개의 DB 행 전체 불변을 확인했다. `artifacts/v17-originals-validation.json`.

검사 수와 최종 결과는 각 기계 판독 JSON/로그를 따른다. ROS2 발견 대기 전 발행된 자료는 구독되지 않으므로, 시험의 발행 수와 수신 수 차이를 곧바로 전송 누락률로 해석하지 않는다. 이 시험은 **실물 Go2의 동작·종단 지연·센서 품질·안전성·RViz 동등 성능 검증이 아니다**.

## 연결 후 남는 검증

실제 토픽·모터 순서·좌표·단위·하드웨어 시각, 관절 자세 일치, odom/외부센서 TF와 카메라 보정, 현재 실행 정책 식별을 확인한다. 실제 네트워크와 센서 크기에서 표시 주기·지연·CPU/GPU·생략 수를 측정한다. 실제 원본의 장기 보존에는 별도 rosbag/Recorder 저장을 명시적으로 사용한다. 현재 최근 버퍼 다운로드를 전체 실행 자동 녹화로 안내하지 않는다.
