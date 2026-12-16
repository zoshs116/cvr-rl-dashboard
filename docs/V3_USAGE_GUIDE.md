# CVR Lab-RL DashBoard 사용 가이드

주소: http://127.0.0.1:8765 · 실행 `./start.sh --open` · 종료 `./stop.sh`

## 바로 확인하기

1. 왼쪽 **Go2 7895 · 통합 분석**을 선택합니다. **정책 구조 → 모델**에서 처리 흐름을 누르면 단계 설정이 열립니다. 신경망은 요약이 기본이며 **연결도 열기 / 연산 목록**에서 세부를 봅니다. **입출력**은 정책 입력과 학습용 가치 판단 입력을 구분합니다.
2. **실행 기록 → 신호 → 3D · 영상 → 3D 자세 열기**를 누릅니다. `9cm 계단 · case76`의 이벤트에서 **385 · 영상 시작**을 선택하면 원본 MuJoCo 클립과 같은 구간을 봅니다. 타임라인·그래프·Step 입력으로 시점을 바꿀 수 있습니다. 3D는 마우스로 회전/확대합니다.
3. **확인할 관절**에서 관절을 선택하면 실제 각도·목표 각도·수집된 토크가 아래 그래프에 연결됩니다. 관절 메시를 직접 선택해도 같은 기능을 수행합니다. 이 7895 기록은 토크가 없어 실제·목표만 표시됩니다.
4. **관심 시점·구간 저장**은 이름과 범위를 앱에 보관합니다. **선택 전후 100 step만**으로 변화를 좁혀 보거나 **다른 실행과 비교**에서 같은 정책의 8cm 기록을 비교합니다. 비교는 각 실행의 첫 표본을 0초로 맞춥니다.
5. **선택 구간 영상 만들기**에서 범위를 지정하면 실제 저장 상태를 별도 MuJoCo 프로세스로 다시 렌더합니다. 선택 관절의 연결 부위를 강조할 수 있고, 생성한 MP4는 실행의 MuJoCo 영상 목록에 저장됩니다. 새 정책 실행이나 원래 학습 환경 실행이 필요하지 않습니다.
6. **보상**은 실행 값과 저장 정의를 구분합니다. 기본으로 0인 항목을 숨기며 검색하거나 전체를 펼칠 수 있습니다. **학습·평가**에는 실제 TensorBoard 지표와 조건별 평가가 있습니다. CSV·SVG·PDF로 내보낼 수 있습니다.

## 샘플에 포함된 실제 자료

- 실제 ONNX 체크포인트7895(547입력→12출력), 관측·행동·보상 정의와 보존된 함수 소스.
- 같은 정책의 9cm/case76(1,251표본), 8cm/case69(814개 진행 표본). 종료 뒤 멈춘 반복 표본은 제외했습니다.
- 이름으로 매핑한12관절, 몸체 위치·회전·속도, 발 접촉력, 실제 각도/속도/직전 적용 목표와 파생 추종 오차.
- 정확한 원본 상태 구간이 확인된 MuJoCo 영상, 기존 URDF·메시, 실제 지형의 표시용 복사본.
- 800개 learner update,796개 시간 기준 로그,9개 별도 평가 결과. 평가 seed와 독립 학습 seed를 혼동하지 않습니다.
- 별도 라이다 고도 맵 참고 자료. 이 사례의 직접 센서 입력이나 영상과 동기화된 관측으로 표시하지 않습니다.

**없어서 표시하지 않는 값:** 이7895 실행의 토크·547차원 전체 관측·원본 정책 출력·매 step 보상·Isaac Sim 영상·카메라 원본. 실제 실행 보상·실물 토크 기록은 기존 **Go2 · V5.3 /19098** 정책에서 별도로 볼 수 있습니다. 다른 정책의 값을7895에 합치지 않습니다.

3D는 기록된 상태를 기존 로봇 자산에 반영한 시각화입니다. MuJoCo 영상과 렌더링·조명은 다릅니다. 실물 통신 지연이나 물리 모델 정확도를 검증한 디지털 트윈이라는 뜻은 아닙니다.

## 새 자료 연결

- **데이터 연결**에서 기존 정책 폴더,CSV,Recorder 기록 또는 **통합 실행 폴더**를 선택합니다.
- 통합 실행의 실제 명세 예시는 `data/sessions/case76-9cm/session.json`입니다. 정책 ID·모델 SHA256·환경/에피소드·시간·관절 이름·단위를 명시합니다. 신호·미디어·자산 경로는 해당 폴더 안으로 제한됩니다.
- 영상 두 칸은 MuJoCo/Isaac Sim입니다. **영상 연결**은 허용 폴더의 실제 MP4/WebM과 시각 매핑을 등록합니다. Isaac Lab의 `RecordVideo`로 만든 파일도 연결할 수 있으며 촬영 작업을 자동으로 시작하지는 않습니다.
- **데이터 연결 → 새 실행 자동 연결**을 켜면 지정된 `data/inbox/`의 하위 실행 폴더를 감시합니다. 정책 ID와 모델 SHA256이 맞는 `session.json`/`recording.json`만 자동 연결합니다. 기본은 꺼져 있습니다. 기존 학습·로봇 프로젝트를 자동 탐색하거나 변경하지 않습니다.

## 다음 실제 수집에 적용하기

`collector.Recorder`는 이미 계산된 값을 받아 저장합니다. `model_sha256`, `signal_specs`, `robot` 매핑을 줄 수 있습니다. 기존 학습·배포 루프에 별도 연동해야 하며 앱 설치만으로 없는 신호가 생기지 않습니다. `새 기록 따라가기`는 수집한 chunk를 약1.5초 간격으로 갱신합니다. 초저지연 로봇 제어 모니터라는 보장은 없습니다.

이미 인코딩된 영상은 `Recorder.add_media(...)`로 연결합니다. 선택적 자동 RGB 클립은 `collector.video.VideoCapture`가 별도 encoder로 저장합니다. 기존 렌더 프레임을 전달해야 하며 simulator를 실행하거나 새로운 이미지를 만들지는 않습니다. interval/trigger·최대 프레임·bounded queue·저장 한도를 사용하고, 수집 누락·오류를 확인해야 합니다. 이벤트 전 프레임 버퍼는 제공하지 않습니다.

```python
from collector.recorder import Recorder
from collector.video import VideoCapture

with Recorder("/path/to/inbox/my-run", policy_id=policy_id,
              model_sha256=model_sha256, signal_specs=specs) as rec:
    with VideoCapture(rec, source="MuJoCo", fps=25,
                      interval_steps=1000, clip_frames=100) as clips:
        # 기존 실행 루프에서 이미 계산한 값·렌더 프레임을 전달합니다.
        rec.record(step=step, time_s=t, signals=existing_signals)
        clips.capture(step=step, time_s=t, rgb=existing_rgb, trigger=event)
```

실시간 제어 루프 밖에서 선택한 환경만 수집하고, VideoCapture를 Recorder보다 먼저 종료합니다. 복사·렌더·인코딩에는 비용이 있으므로 원래 정책 속도는 별도로 측정해야 합니다. Rerun3D는 연결한 기록을 재생합니다. 현재 자동 chunk 갱신은 신호 중심이며 로봇의 연속 네트워크 스트리밍 adapter는 별도 연동 범위입니다.

## 참고한 공식 구조

- Rerun0.39의 [URDF loading/dynamic joint transforms](https://rerun.io/examples/robotics/animated_urdf)와 WebViewer를 사용합니다.
- [MuJoCo Python Renderer](https://mujoco.readthedocs.io/en/stable/python.html)를 사용해 저장 상태만 다시 표시합니다.
- [Isaac Lab 공식 영상 기록 방식](https://isaac-sim.github.io/IsaacLab/main/source/how-to/record_video.html)의 결과 파일을 같은 media 명세로 연결합니다. 이 PC에서 동일7895 정책의 Isaac 영상을 검증한 것은 아닙니다.

3D의 첫 실행은 WebViewer/Wasm과 원본 메시를 불러오므로 잠시 걸립니다. 원본 메시와 지형을 재사용하며 성능은 브라우저의 하드웨어 가속에 영향을 받습니다. 기본 화면은 가벼운 요약과 신호만 표시하고,3D는 명시적으로 열 때 불러옵니다. 실제 재렌더는 현재 free-root와 named-joint 상태 형식의 MuJoCo 장면을 지원합니다.
