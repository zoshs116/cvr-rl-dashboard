# CVR Lab-RL DashBoard

강화학습 정책 구조, 학습 지표, 영상, 시점별 로봇 신호와 센서 기록을 함께 살펴보는 로컬 대시보드입니다.

## 처음 설치하기

Ubuntu에서 Python 3.11, Node.js 22 또는 24, npm, Git과 FFmpeg를 준비합니다. 공유 화면은 별도 비공개 저장소 [cvr-rl-share-viewer](https://github.com/zoshs116/cvr-rl-share-viewer)를 서브모듈로 연결하므로 두 저장소의 읽기 권한이 필요합니다.

```bash
git clone --recurse-submodules https://github.com/zoshs116/cvr-rl-dashboard.git
cd cvr-rl-dashboard
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install -e . --no-deps
npm ci --prefix frontend
npm run build --prefix frontend
npm ci --prefix share-viewer
npm run build --prefix share-viewer
./start.sh --open
```

브라우저에서 [로컬 대시보드](http://127.0.0.1:8765)를 엽니다. 상태는 `.venv/bin/python manage.py status`로 확인하고 `./stop.sh`로 종료합니다. 기존 복제본에서 공유 뷰어를 맞추려면 `git submodule update --init --recursive`를 실행한 뒤 다시 빌드합니다.

## 데이터와 선택 기능

- 처음 설치하면 빈 작업 공간으로 시작합니다. [새 자료 가져오기](#새-자료-가져오기)에서 정책과 기록을 연결하세요. 기본 저장 위치는 `data/`이며 `POLICY_INSPECTOR_DATA`로 변경할 수 있습니다.
- 실험 데이터, 가중치, 녹화물, 계정 설정과 빌드 출력은 Git에서 제외합니다. 실험 자료는 별도로 백업하세요.
- S3 호환 저장소를 사용하려면 `.venv/bin/python -m pip install -e '.[sharing]'`으로 추가 의존성을 설치하고 계정 설정은 로컬에 보관합니다. 공유 뷰어를 빌드해도 외부에 자동 배포되지 않습니다.
- 기본 검사는 `.venv/bin/python -m pytest -q`와 `node tools/check_analysis_logic.cjs`로 실행합니다. 실제 기기 기록이 필요한 검사는 해당 자료가 없으면 건너뜁니다.
- `tools/`의 실험별 재현 도구는 당시 사용한 외부 디렉터리, 모델, 시뮬레이터가 필요할 수 있습니다. 공유 화면 브라우저 검사에는 해당 테스트 자료에 맞는 `CVR_AUDIT_RECORD_ID` 또는 `CVR_AUDIT_COURSE_ID`를 환경변수로 설정합니다.

## 외부 뷰어

**실시간 외부 뷰어:** 실행 기록 → 실시간 상단의 **MuJoCo / Isaac Sim**을 누르면 이 PC에서 각 앱의 별도 창을 엽니다. 수신 준비 또는 저장 자료 미리보기를 먼저 시작하세요. 두 창을 함께 열 수 있고, 같은 버튼을 다시 누르면 해당 창만 닫습니다. 수신을 정지하면 그 수신 설정에 연결된 창도 종료합니다. 각 창은 대시보드 화면 정지와 독립적으로 최신 수신을 따라갑니다.

등록된 URDF·메시·관절 매핑을 두 뷰어에 공통으로 사용합니다. MuJoCo는 공식 passive viewer, Isaac Sim은 설치된 SDK의 렌더 앱을 사용하며, 받은 자세만 적용합니다. 물리 예측·정책 재실행·로봇 제어 기능은 아닙니다. 위치 미수신·수신 지연·저장 자료 재생은 별도로 표시합니다. 센서 영상·점군은 기존 대시보드에서 확인합니다. 실행 전에 데스크톱·설치 환경·관절 매핑을 검사하고, 실패하면 화면에 이유를 표시합니다. Isaac 환경을 옮긴 경우 서버 시작 전에 `POLICY_INSPECTOR_ISAAC_PYTHON`을 해당 Python 경로로 설정하세요.

공식 API 참고: [MuJoCo passive viewer](https://mujoco.readthedocs.io/en/3.3.6/python.html#passive-viewer), [Isaac Sim standalone Python](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/python_scripting/manual_standalone_python.html).

## 기존 워크스페이스의 버전별 기록

아래 예시와 로컬 링크는 당시 워크스페이스 기준입니다. 새로 설치한 환경에서는 해당 기록을 별도로 가져와야 합니다.

**V5.4 평지/Point-LIO 추가:** 동일model19098과 원래 관측/행동 관리자로 새32초 MuJoCo 영상·235입력/12출력·관절/토크/IMU/접촉·시뮬 점군을 기록했습니다. 당시 실물 위치 유지2회, 별도 LiDAR1161프레임·IMU·Point-LIO odom과 원래 학습 로그도 연결했습니다. 시뮬 위치 보정은 정답 위치를 썼으며 실제 Point-LIO 자료와 구분합니다. [바로 보기](http://127.0.0.1:8765/?policy=980ed06683089e9991c6&view=signals) · [사용법과 자료 범위](docs/V18_USAGE.md). 실물 연결은 아직 시작하지 않았습니다.

**현재 V17:** **학습·평가 → 정리 그래프**에 실제 접촉 비교와 PPO120 보상 그림을 넣었습니다. 원하는 성공률/구간 비교 그림을 요청하면 원본·조건과 함께 등록합니다. **실행 기록 → 실시간**에는 ROS2 읽기 전용 수신기, Go2 URDF/관절 신호·카메라/점군 표시와 최근 신호 저장을 준비했습니다. 로컬 ROS2 전송을 검증했으며 실물 Go2 연결은 아직입니다. **“Go2 연결했어. 실시간 대시보드 연결해줘”**라고 요청하면 실제 토픽·관절 순서를 확인하고 연결합니다. [사용법](docs/V17_USAGE.md) · [사례·플랜](docs/V17_PLAN.md) · [검증과 현재 한계](docs/V17_VALIDATION.md).

**관절 선택 지연:** 무관한 로봇 부위의 재질 갱신을 제거했습니다. 실시간 센서 오픈소스 조사와 실제 선택 지연 측정은 [조사·검증](docs/V16_LIVE_AND_SELECTION_REVIEW.md)을 참고하세요.

**현재 보완:** 영상 정지·탐색의 시점 일치, 원본 시간축, 배포 설정, 복합 정책 식별/영상 정합 검증, 분석 선택 유지와 북마크 재생을 보완했습니다. [수정·검증](docs/V15_VALIDATION.md) · [Go2 실시간 계획과 RViz 역할](docs/GO2_LIVE_PLAN.md).

**장면·페이지 관리:** 시간축의 **북마크 추가**로 시점·관절·신호를 저장하고, 왼쪽 **페이지**에서 폴더와 실행 페이지를 정리한다. **3D 확대 분석** 상단에서 같은 폴더의 페이지와 실행을 바로 바꿀 수 있다. [간단한 사용법](docs/V13_USAGE.md) · [구현 플랜·검토](docs/V13_PRESENTATION_PLAN.md).

센서 3D 위의 **맵·로봇 / 점만**으로 현재 장면과 이전 점 전용 화면을 선택할 수 있다. 같은 자료와 선택 시점을 유지하며 확대 안에서도 전환한다. [센서 보기 사용법·검증](docs/V12_SENSOR_DISPLAY.md).

원본 체크포인트/설정/기존 학습 환경은 변경하지 않습니다. viewer는 별도 `.venv`를 사용하고, 가져온 분석 기록은 `data/`에 저장합니다. 배포·로봇 명령·보상 설정 변경 기능은 없습니다.

## 실제7cm 한 단차 · 안정 유지 성공/실제 낙상 · V11

[현재 사용법·사례 선정·검증](docs/V11_USAGE_AND_VALIDATION.md) · [수정 플랜](docs/V11_RECORDING_CORRECTION_PLAN.md)

현재 대표 실행은 **성공 · 한 발씩 하강 → 안정 유지**, **실패 · 착지 → 실제 낙상** 두 개다. 각 실행에 연속 MuJoCo 영상 하나씩을 연결하고, 영상·신호·센서·자세의 원본 구간을 일치시켰다. 성공 7.78–12.62초/243표본, 실패 7.82–14.84초/352표본이다. 전체30초 원본도 보존했다. 초기 기립은 대표 구간에 포함하지 않는다. 이전 V9의 짧은 회복/자세 이탈 사례는 파일을 보존하고 목록에서 교체했다.

## 이전 V9 기록

[사용 가이드](docs/V9_USAGE_GUIDE.md) · [교체 플랜](docs/V9_RECORDING_REPLACEMENT_PLAN.md) · [검증·비판 보고](docs/V9_VALIDATION.md)

센서 재생 중 패널 깜빡임을 수정했다. 실제 1m × 0.6m 격자의 범위·간격을 표시하고 높이 맵을 키웠으며, 확대 화면 안에서도 재생·정지와 시점 이동이 가능하다. [V10 변경 및 실제 브라우저 검증](docs/V10_VALIDATION.md).

V9에서는 실제7cm단차하나+하부평지로 바꾸고, 밝은맵·좌우다리색·탑뷰·1배속/0.5배속VP9와 같은 실행의547입력·토크·273높이격자·Go2URDF/맵을 연결했다. V11에서는 이 구조를 유지하며 대표 동작과 공통 재생 구간을 바로잡았다. 기존13주제·같은확대작업대·실제120업데이트 학습기록을 유지한다. [실행 기록](http://127.0.0.1:8765/?policy=8d619640cc193b9110cb&view=signals) · [센서3D](http://127.0.0.1:8765/?policy=8d619640cc193b9110cb&view=sensors).

후속 작업은 [대시보드 사용 방향과 자료 정리 기준](docs/PRODUCT_DIRECTION.md)을 따른다. 공통 정책 정보, 시뮬 기록 분석, 실물 실시간 수신의 역할을 구분한다.

기본 정책 **Go2 · 최종 연결 PPO120**은 새 성공·실패 실행과 실제 높이 입력/토크·추가학습 기록을 제공합니다. **Go2 7895 · 통합 분석**에서는 처리 흐름·한국어 입력/보상 정의·학습/평가를 확인합니다. **실행 기록 → 신호**에서 목적별 신호와 TensorBoard형 카드로 시작하고, **3D·영상 → 확대해서 분석**에서 관절을 누르면 주황색 선택과 옆 분석창이 연결됩니다. 3D와 영상은 동일 너비이며 MuJoCo/Isaac Sim은 하나의 선택기로 바꿉니다. 관심 구간, 실행 비교, 강조 영상 생성·저장과 원본 구간 내보내기를 제공합니다. 자동 연결과 RGB 클립 수집은 opt-in입니다.

미수집 토크·입력·보상·Isaac 영상은 생성하지 않습니다. 샘플의 센서 자료는 시간 정합되지 않은 별도 참고 캡처입니다. 기존 정책/학습 코드 변경 없이 앱 저장소 복사본으로 연결했습니다. 실제 로봇 네트워크 통신이나 물리 예측을 자동 제공하는 도구는 아닙니다.

## 이전 UI 기록 · 2026-10-27

[디자인 플랜](docs/UI_REDESIGN_PLAN.md)을 작성하고 [비판 검토](docs/UI_DESIGN_REVIEW.md) 후 화면 틀을 재구성했습니다.

- **정책 구조:** 모델 / 입출력. 모델 상세는 선택할 때 열고 연산 목록으로도 탐색합니다.
- **실행 기록:** 신호 / 보상 / 센서. 신호 검색·선택, 화면 안의 재생 조작, 실제 원본 값 표를 제공합니다.
- **학습·평가:** 학습 / 평가. 시간 축과 조건을 구분하고 설정·원본 결과는 필요할 때 엽니다.
- Pretendard를 로컬에 포함했습니다. 3개 영역, 일관된 버튼과 색상, 모바일 탐색과 키보드용 dialog를 사용합니다.

[실제 화면과 검증 결과](docs/UI_V2_VALIDATION.md)를 확인할 수 있습니다.

V2 단계는 실제 자료에 연결한 UI 틀이었습니다. 현재 범위는 위 V9 사용 가이드를 따릅니다. 새 RL 수집 로직이나 원본 정책은 변경하지 않았으며, 데이터 호출을 `frontend/src/workspace.ts`로 분리해 후속 로직 변경에 대비했습니다. 기존 검증 문서의 6탭 화면과 스크린샷은 이전 UI 기록입니다.

## 현재 사용할 수 있는 것

- 정책 목록과 실제 ONNX 연결·모듈/연산·가중치 분포 탐색.
- actor/critic 관측 명세, 전처리·history·action/deploy 설정 확인.
- 실행 CSV: 환경·에피소드 분리, step 재생/입력, 사건 이동, 원본 신호 표·차트.
- 항목별 보상·합계 잔차, 보상 계수·함수·파라미터, 보존된 함수 소스 확인.
- TensorBoard scalar: learner update와 `/time` 경과 초 기록을 분리.
- 체크포인트·task·물리 조건을 분리한 평가 결과, 평가 seed 표, 설정 diff.
- 원본 CSV/JSON, SVG/PDF/PNG 신호 그림, 평가 그림과 출처 ZIP 내보내기.
- Rerun 0.39.0 로컬 센서 뷰어: image/depth/pointcloud/2D scan 및 elevation map.
- opt-in Recorder: 기존 실행 결과와 선택 layer activation/gradient 기록, 제한된 비동기 큐와 저장 상한, 새 chunk만 추가하는 live follow.

보상·카메라·전체 actor 입력·gradient가 과거 로그에 없으면 `미수집`입니다. 원시 값이나 의미를 만들지 않습니다. `scene state`와 실제 policy input, 평가 seed와 training seed도 구분합니다.

## 연결된 실제 자료

1. Go2 V5.3 / model_19098: ONNX 235→12, 저장된 학습·배포 설정, 플랫폼 평가의 2개 환경·2,040행·32개 보상 항목과 실기 telemetry.
2. Go2 계단 model_7895: ONNX 547→12의 실제 분기 구조, 800 learner update, 별도 elapsed-time 기록, 조건별 평가 JSON과 보존된 보상 소스.
3. Cartpole centered efficient: ONNX 4→1, 실제 학습 logger. 로봇에 종속되지 않는 import 확인용 실제 프로젝트입니다.
4. 최종 연결 PPO120: A + FR fit100 + 보존 R40 + 연결120의 정확한 실행 묶음. V11 대표 구간은 성공243표본/실제낙상352표본이며 각각 같은 수의273높이입력 프레임과1280×720/50fps 연속 VP9 영상1개, 같은 맵/Go2 URDF를 제공한다. 원본 전체30초와 실제추가학습120업데이트도 보존했다. 이전3단case2/1과V9선정은파일보존/목록교체했다.
5. 라이다 elevation map: 별도 bag에서 만들어진 참고 capture. 위 실행 episode와 정합되지 않았으며 actor 입력이라고 표시하지 않습니다.

7895의 `terrain`은 actor에도 들어가는273개 시뮬 지형 높이입니다. 물리 라이다 영상이나 현재 참고 NPZ와 동일한 자료로 간주하지 않습니다. 선택된 실행에는 당시 전체547차원 입력·273개 격자 원본이 없습니다. 확인한 기존 자료에는 동기화된 카메라 기록이 없어 초기 정책에 카메라 영상을 생성하지 않았습니다.

## 새 자료 가져오기

UI의 **정책·기록 가져오기**에서 폴더 경로와 종류를 선택합니다. 기본 허용 경로는 기존 artifact/log/experiment 폴더와 앱 data 폴더입니다. 추가 경로는 서버 시작 전에 `POLICY_INSPECTOR_ALLOWED_ROOTS=/absolute/path` 환경변수로 지정합니다.

CLI도 제공합니다.

```bash
.venv/bin/policy-inspector import /path/to/policy-bundle --name '정책 이름'
.venv/bin/policy-inspector list
.venv/bin/policy-inspector trace POLICY_ID /path/to/trace.csv --name '평가 실행'
.venv/bin/policy-inspector recording /path/to/recording --policy-id POLICY_ID
```

Bundle: `exported/*.onnx`, `training_params/{env,agent}.yaml` 또는 `params/`, `tensorboard/events.*` 또는 최상위 `events.*`를 인식합니다. 임의 Python task/config를 import해서 실행하지 않습니다. YAML의 Python 태그는 데이터로만 읽습니다. training checkpoint pickle은 자동 실행하지 않습니다.

CSV: `env`/`env_id`, `episode`/`episode_id`, `step`/`step_id`/`episode_step`, `time_s`/`elapsed_s` 등을 인식합니다. 나머지 numeric 열을 신호로 보존하고 NaN/Inf는 null로 표시합니다. 없는 단위를 추측해 붙이지 않습니다. `transition_done`은 기록된 event이며 termination 이유를 생성하지 않습니다.

## 실시간 수집 연결

기존 실행 코드가 계산한 값을 Recorder에 전달합니다. import 가능한 collector는 서버·Rerun·torch를 자동 import하지 않습니다.

```python
from collector.recorder import Recorder

# Use a NEW directory for every execution.
with Recorder('data/recordings/my-run',
              policy_id='REGISTERED_POLICY_ID', policy_name='My policy',
              checkpoint='/path/to/model', metadata={'name':'Evaluation 01'},
              sample_every=1, capacity=256, max_bytes=1024**3) as rec:
    # Run your EXISTING loop; don't add an extra forward or env.step for the UI.
    # rec.record(step=step, env_id=env_id, episode_id=episode_id,
    #     time_s=sim_time, observations=obs_t, policy_input=consumed_tensor,
    #     action=action_t, applied_action=command,
    #     reward=reward_t, reward_terms=final_weighted_dt_contributions,
    #     terminated=terminated, truncated=truncated)
    pass
```

실제 실행 루프에 위 `record` 호출을 넣고, 첫 chunk가 작성된 후 UI에서 `Recorder 실행 기록 폴더`로 가져옵니다. 선택한 실행의 `현재 따라가기`를 켜면 새 chunk를 추가 조회합니다. 종료하면 같은 기록을 replay합니다. 다른 환경이 섞이지 않게 env/episode ID를 실제 lifecycle에 맞춰 지정해야 합니다.

Isaac Lab managed env용 `collector.isaaclab.capture_transition`은 이미 계산된 reward manager의 weighted rate에 `step_dt`를 적용합니다. **이 함수에는 해당 전이에 사용한 obs_t/action_t와 실제 step 결과를 전달해야 합니다.** 기존 `env.step()`을 다시 호출하지 않습니다. getter semantics는 설치 버전별로 검증해야 합니다.

선택 layer:

```python
rec.attach(model, ['actor.0', 'actor.2'], capture_gradients=True)
# Existing model forward/backward proceeds normally.
rec.record_update(update=update, metrics={'loss': loss_value, 'learning_rate': lr})
```

activation은 첫 batch 원소·선택 레이어·최대 1024개 sample로 제한합니다. gradient norm은 backward hook에서 얻은 optimizer 전 값이며 gradient clipping 후 값이라고 해석하지 않습니다. CPU 복사로 GPU sync 비용이 생길 수 있어 먼저 수집 부하를 측정해야 합니다. viewer queue가 가득 차면 telemetry를 버리고 drop 수를 기록합니다. `save_array`는 파일 쓰기이므로 hard real-time 제어 경로에서 호출하지 마세요.

## 카메라·라이다 기록

```python
image_ref = rec.save_array('front_rgb', rgb_uint8)  # [H,W,3], RGB
cloud_ref = rec.save_array('cloud', xyz)          # [N,3+]
rec.record(step=step, env_id=env_id, episode_id=episode_id,
    observations=obs_t, action=action_t,
    sensors=[
        {'id':'camera_raw','kind':'image','role':'reference','path':image_ref,
         'frame_id':'camera_optical','source_stamp':source_stamp},
        {'id':'lidar','kind':'pointcloud','role':'estimator_input','path':cloud_ref,
         'frame_id':'lidar','tolerance_steps':0},
    ])
```

지원 kind는 `image`, `depth`, `pointcloud`, `scan`; depth에는 `depth_units_per_meter`, scan에는 `angle_min`, `angle_increment`, `range_min`, `range_max`를 제공합니다. camera에 `camera_matrix`와 `resolution`, sensor transform에 `translation`·`quaternion_xyzw`를 제공할 수 있습니다. 보정이 없는 자료를 자동 합성 투영하지 않습니다.

실제 소비한 이미지 텐서는 `policy_input` 또는 별도의 `role=policy_direct` 프레임으로 기록해 crop/resize/normalize 후 값임을 명확히 하세요. 원본 camera frame을 가까운 시각이라는 이유만으로 실제 입력이라고 간주하지 않습니다. 센서 timestamp·clock domain·consume time은 descriptor에 보존하며, 현재 viewer의 자동 정합은 같은 env/episode의 기록 step과 명시적 tolerance 기준입니다. 다른 clock 자동 보정은 지원하지 않습니다.

## 검증과 한계

`tests/`는 env/episode 분리, 보상 합계·결측값, inert YAML, 시간 축 분리, live append, 센서 경계·RRD 생성, API·CSV·벡터 export를 검사합니다. 별도 PyTorch 검증은 출력/RNG/BN buffer/gradient 동일성과 hook 제거를 확인했습니다. 브라우저 검증과 측정 수치는 [검증 보고](docs/VALIDATION.md)에 기록합니다.

현재 범위: 로컬 replay/분석과 opt-in 기록. 기존 학습 프로세스에 자동 주입하거나 실제 로봇을 연결하지 않았습니다. 실제 Isaac Lab run에서의 overhead, ROS bag 전체를 자동 import하는 bridge, 여러 독립 training seed의 통계 CI, 임의 알고리즘 수식 자동 복원은 완료했다고 주장하지 않습니다. Rerun과 Python SDK는 모두 0.39.0으로 고정했습니다.

[계획 대비 구현 현황](docs/IMPLEMENTATION_STATUS.md)



2026-10-29 실시간 화면 보완: [V19 사용·검증](docs/V19_VALIDATION.md). 좌우1:1·네 가지 보기·독립3D cursor·표시 장착 변환 방향 수정. Go2는 사용자가 연결 해제했으며 수신기는 정지 상태다.

로봇 없이 실제 화면을 확인하려면 **실행 기록 → 실시간 → 저장 자료 미리보기**를 사용한다. 기립·전후진·회전32초 기록을 같은3D/그래프 경로로 반복 재생한다. [V20 사용·검증](docs/V20_VALIDATION.md).

2026-10-30 녹화/실시간의 **로봇 자세 · 점군 · 센서 좌표 · 로봇+센서** 조작을 통일했다. 재로딩 없는 보기 전환·센서 시점 표시·손상 프레임 격리·표시용 메시 캐시·반응형 버튼 배치를 적용했다. [V21 사용·구조 점검·검증](docs/V21_VALIDATION.md).

2026-10-30 V22 보완: 센서 공통 시각·정지 재연결 자세·데이터별 갱신 상태·실패 캐시 재시도, 선택한 실물 실행 저장, 원본 포함 백업/새 폴더 복원과 상태/센서 분리 전송을 적용했다. [V22 사용·검증](docs/V22_VALIDATION.md).

2026-11-06 드론 폴더에 YOLO 사람 감지·정지·재개 페이지를 추가했다. 영상 5종, 3D·프로펠러 회전, 신호 84개와 RGB·깊이·점군 원본을 같은 실행 시각으로 재생한다. [사용·수집·검증](docs/DRONE_YOLO.md).
