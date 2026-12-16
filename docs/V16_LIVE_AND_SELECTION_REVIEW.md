# 실시간 관절 분석·센서 표시 조사와 선택 지연 보완

2026-10-29.

## 실시간 사용 방향

URDF/메시는 처음에 한 번 읽고, Go2에서 관절 각도와 몸체 자세·위치 추정값을 계속 받아 움직인다. 관절 클릭은 이미 수신하는 채널 중 표시할 항목을 선택하는 동작이어야 한다. 클릭한 뒤부터 그 신호를 수집하면 사건 이전 기록을 잃으므로 기본 상태·명령은 계속 받으며 bounded buffer에서 최근 구간을 표시한다. 장기 원본 저장은 기존 방침대로 사용자가 선택한다.

관절 선택 → 주황색 강조 → 해당 관절 q/dq/추정 토크/기록된 목표/오차 그래프라는 현재 조작을 재사용할 수 있다. 실시간에서도 UI 선택이 로봇 제어에 영향을 주지 않게 수신 경로를 분리한다. 없는 목표·추정값을 영상이나 URDF에서 만들어내지 않는다.

**현재는 저장 기록 분석만 구현됐다.** 실물 Go2 수신, live pose·점군·카메라 스트림과 종단 지연 검증을 이번 수정에서 완료한 것은 아니다.

## RViz와 비슷한 표시가 가능한가

웹 대시보드라서 원본 점군·이미지의 내용이나 공간 정밀도가 자동으로 낮아지는 것은 아니다. 같은 형상과 원본 좌표·픽셀·보정값을 유지할 수 있다. 렌더러의 조명/색 처리 등 화면 표현은 달라질 수 있다. 같은 데이터 양에서도 fps/지연까지 같다는 보장은 없으며 native와 browser의 메모리·GPU·전송·디코딩 비용을 같은 조건에서 비교해야 한다.

이미지와 점군은 관절 스칼라보다 훨씬 크다. 예를 들어 RGB1920×1080×3byte×30Hz는 압축 전 약187MB/s이고,10만점×XYZ float32×10Hz는 다른 필드 없이 약12MB/s다. 이는 예시 계산이며 현재 Go2의 실제 설정/측정값이 아니다.

효율적인 구현은 다음을 분리한다.

- 관절/IMU/정책 스칼라: 작은 메시지로 계속 수신, 표시와 원본 수집 주기 구분.
- 카메라: 제공되는 compressed stream/하드웨어 디코딩 활용 후보. 압축 방식에 따른 화질·지연도 표시.
- 점군: 바이너리 전송, GPU 표시, 표시용 축소와 원본 보존 구분. 무조건 축소하거나 낮은 화질을 기본 전제로 삼지 않는다.
- 모든 자료: source timestamp·clock·좌표를 보존하고, 채널별 마지막 수신 시각과 오래된 자료 여부를 표시.
- 브라우저의 현재 Rerun은 호환성을 위해 WebGL을 명시했다. 설치된0.39 SDK는 WebGPU 옵션도 제공한다. 실제 GPU adapter와 브라우저에서 검증한 뒤 fallback과 함께 적용할 수 있으나 이번에 무조건 바꾸지는 않았다.

비교 시험은 같은 rosbag/MCAP, 같은 로봇 자산, 동일 점 개수·센서 주기·영상 해상도와 축적 길이로 RViz와 브라우저를 실행해 fps·지연·CPU/GPU·메모리를 확인한다. 현재 headless 선택 프로파일을 실물 LiDAR 성능 비교로 해석하지 않는다.

## 확인한 기존 구현

| 후보 | 확인된 내용 | 현재 앱에서 활용할 방향 |
|---|---|---|
| Rerun + Rewire | ROS2 상태를 Rerun으로 연결. Image/CompressedImage/CameraInfo/PointCloud2/LaserScan/JointState/TF, robot_description URDF 변환 문서 제공 | 기존 Rerun 3D를 유지하면서 표준 센서/TF 수신 브리지 재사용을 우선 검토. Unitree LowState와 정책 내부 관측/action은 별도 매핑 확인 |
| Lichtblick | Foxglove Studio에서 분기한 오픈소스 기반 도구. 웹/데스크톱,3D·Image·그래프 패널과 ROS2 WebSocket/Rosbridge live 연결 | live 패널 구성·topic 상태/속도 표시·기록/실시간 전환의 구현 참고. 앱 전체를 단순한3D 컴포넌트처럼 붙일 수 있다고 가정하지 않음 |
| ros3djs | Robot Web Tools의 웹 ROS3D 라이브러리 | 직접3D를 만들 때의 대안. 현재 앱에는 Rerun·부위 매핑·시간축이 있으므로 새 렌더러로 교체하는 우선순위는 낮음 |

Rewire 최신0.13.x는 Rerun0.40 기반이라고 명시한다. 현재 앱의0.39와 그대로 호환된다고 가정하면 안 된다. 도입 시 bridge·Python SDK·WebViewer의 버전과 데이터 형식 지원을 함께 맞춰 시험해야 한다. 이번에 설치/통합하지 않았다.

공식/프로젝트 자료:

- [Rewire 지원 메시지](https://docs.rewire.run/supported-types), [소스](https://github.com/rewire-run/rewire), [버전별 변경](https://rewire.run/releases).
- [Rerun SDK·Viewer와 라이선스](https://rerun.io/docs/reference/about), [성능 진단](https://rerun.io/docs/howto/visualization/diagnose-performance), [구조](https://github.com/rerun-io/rerun/blob/main/ARCHITECTURE.md).
- [Lichtblick 소스](https://github.com/lichtblick-suite/lichtblick), [시각화 패널](https://lichtblick-suite.github.io/docs/docs/visualization/introduction/), [live 연결](https://lichtblick-suite.github.io/docs/docs/connecting-to-data/live-data/). 저장소는 대부분의 기능을 MPL2.0으로 제공하는 open-core 모델로 설명한다.
- [ros3djs 소스](https://github.com/robotwebtools/ros3djs).

## 확인된 선택 지연과 적용한 수정

기존 화면은 같은 canvas를 유지하고 모델 전체를 네트워크로 다시 보내지는 않았다. 하지만 매 선택마다17개 시각 부위의 색상 필드를 다시 보냈다. Rerun CPU 프로파일에서 DAE parser·mesh cache·수치 문자열 파싱을 확인했다. 색상만 바뀌어도 관련 Asset3D를 다시 해석하는 비용이 있어, 무관한 큰 DAE 메시까지 갱신한 것이 주요 병목이었다.

기존 API 동작은 유지하고 선택적 증분 API를 추가했다. 브라우저가 채널에 실제 적용한 마지막 관절만 기억하고, 그 부위를 원래 색으로 돌린 뒤 새 부위만 주황색으로 만든다. 중간에 취소된 요청은 적용한 선택으로 기록하지 않는다. 처음의 빈 선택·같은 부위 재선택은 전송하지 않으며 recording 교체 시 적용 상태를 초기화한다. 원본 모델·pose·신호·메시 품질은 바꾸지 않았다.

동일한 headless Chromium WebGL 환경에서6회 선택을 비교했다.

| 항목 | 수정 전 | 수정 후 |
|---|---:|---:|
| 색상 patch payload | 약29.8KB | 약3.4–5.1KB |
| 선택 뒤 main-thread long task | 약1,623–1,640ms | 약54–270ms |
| 그래프 DOM 표시 | 약60–1,726ms | 약61–146ms |
| 같은3D canvas 유지 | 유지 | 유지 |

DOM의 색상 적용 표식은 채널에 bytes를 보냈다는 뜻이며, GPU의 실제 표시 완료 시간은 아니다. CPU profiler 자체도 측정 부하가 있다. 이 수치는 이 자료/환경의 관절 선택 측정이며 모든 로봇·GPU·live 센서에 대한 보장이 아니다. 특히 몸통처럼 선택한 대형 DAE 자체는 여전히 해석 비용이 있다. 더 큰 개선이 필요하면 정적 geometry와 시각 선택 표현의 분리/미리 준비된 asset을 별도로 검토한다.

근거: `artifacts/v16-before/browser-timings.json`, `server-profile.txt`, `cpu-profile.json`; `artifacts/v16-after/browser-timings.json`; `artifacts/v16-performance-comparison.json`.

검증: 빌드 통과, pytest52개 통과. 실제 렌더된 주황 픽셀의 이전 부위 복원·선택 해제·빠른 연속 선택·몸통·확대·실행 전환은 `tools/verify_selection_v16.py`와 `artifacts/v16-after/selection-validation.json`에 기록한다. 테스트별 완료 여부는 JSON이 기준이다.
