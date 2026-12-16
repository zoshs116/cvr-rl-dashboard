# CVR Lab-RL DashBoard

정책의 입출력과 학습 지표를 살펴보고, 특정 시점에서 관절 자세·목표값·센서 신호를 비교하는 로컬 연구 도구입니다. 선택한 장면을 읽기 전용 링크로 공유할 수 있습니다.

[설치와 실행](#설치와-실행) · [예제 따라 하기](#예제-따라-하기) · [내 데이터 등록](docs/DATA_GUIDE.md) · [공유 링크와 노션](docs/SHARING.md) · [사용 범위](USAGE.md)

![합성 예제에서 목표 각도와 관절 위치, 추종 오차를 비교하는 동작 분석 화면](docs/images/analysis.png)

## 설치와 실행

Ubuntu 기준입니다. Git, Python 3.11과 venv, Node.js 22 또는 24, npm, FFmpeg를 준비하세요. GitHub 계정에 이 저장소와 [공유 뷰어](https://github.com/zoshs116/cvr-rl-share-viewer)의 읽기 권한이 모두 필요합니다. 로컬 분석과 미리보기는 Cloudflare·Vercel 계정 없이 사용할 수 있습니다.

### 1. 내려받기

```bash
git clone --recurse-submodules https://github.com/zoshs116/cvr-rl-dashboard.git
cd cvr-rl-dashboard
git submodule status
```

`share-viewer` 앞에 `-`가 보이면 `git submodule update --init --recursive`를 실행하세요. 저장소가 없다고 나오면 두 저장소의 권한과 현재 GitHub 로그인 계정을 확인하세요. ZIP 다운로드에는 서브모듈 코드가 빠집니다.

### 2. 설치하고 빌드하기

이후 명령은 저장소 최상위 폴더에서 실행합니다. `python3.11` 명령이 없는 경우 Python 3.11 환경을 활성화하고 첫 줄에 해당 Python 실행 경로를 사용하세요.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install -e . --no-deps
.venv/bin/python -m pip check
npm ci --prefix frontend
npm run build --prefix frontend
npm ci --prefix share-viewer
npm run build --prefix share-viewer
```

고정 버전을 설치하기 어려운 환경에서는 새 가상환경에서 두 `pip install` 명령 대신 `.venv/bin/python -m pip install -e '.[dev,sensors,media,sharing]'`을 사용할 수 있습니다. 3D 기록 호환을 위해 Python과 웹 뷰어에 같은 Rerun 0.39.0을 사용합니다.

### 3. 실행하기

```bash
./start.sh --open
```

[127.0.0.1:8765](http://127.0.0.1:8765)에서 **정책을 연결해 시작하세요**가 보이면 정상입니다. 처음에는 빈 작업 공간입니다.

| 작업 | 명령 |
| --- | --- |
| 상태 확인 | `.venv/bin/python manage.py status` |
| 종료 | `./stop.sh` |
| 다른 포트로 시작 | 종료 후 `./start.sh --port 8877 --open` |
| 실행 오류 확인 | `tail -n 40 data/server.log` |
| 업데이트 | 종료 후 `git pull --ff-only`, `git submodule update --init --recursive`를 차례로 실행하고 설치·빌드 반복 |

기본 저장 위치는 `data/`입니다. 다른 경로를 쓰려면 서버와 가져오기 명령을 실행하는 **같은 터미널**에서 먼저 `export POLICY_INSPECTOR_DATA="$HOME/rl-workspace"`를 설정하세요. 서버 상태와 로그는 계속 프로젝트의 `data/`에 남습니다.

## 예제 따라 하기

로봇이나 실제 모델 없이 4초짜리 회전 관절 동작을 확인합니다. 예제에는 학습되지 않은 입력 전달용 ONNX, URDF, 신호 CSV와 합성 점군이 들어갑니다. 실제 연구 결과나 촬영 영상은 포함하지 않습니다.

```bash
.venv/bin/python -m examples.arm.create
```

1. 출력된 주소를 열거나 화면을 새로고침하고 **합성 예제 · 회전 관절 → 동작 분석 → 신호**를 여세요. 다른 포트를 사용 중이라면 그 포트에서 여세요.
2. **관심 시점 이동 → 50 · 목표 변경**을 선택하세요. 1.00초에 주황 점선인 목표값이 0.8 rad로 바뀝니다. 파란 관절 각도는 아직 0 rad라서 보라색 오차가 0.8 rad입니다.
3. 한 표본 앞으로 이동하면 1.02초에 각도가 0.08 rad, 오차가 0.72 rad입니다. **북마크 추가**로 이 시점을 저장할 수 있습니다.
4. **3D · 영상**에서 회전축을 선택하고 **센서** 탭에서 0.2초 간격의 합성 점군을 확인하세요. **학습·평가**에는 본인의 학습 로그나 평가 결과를 등록하면 해당 지표가 나타납니다.
5. **공유**에서 **영상**을 해제하고 **3D·맵**과 **수집된 신호**를 선택하세요. **공유본 만들기 → 미리보기**로 로컬 재생을 확인합니다. 외부 링크는 [개인 배포 설정](docs/SHARING.md)을 마친 뒤 만들 수 있습니다.

예제는 작업 공간의 `examples/arm/`에 한 번만 생성됩니다. 연구용 작업 공간과 분리하려면 예제를 만들기 **전**에 별도 데이터 경로를 지정하고 서버를 다시 시작하세요.

## 내 연구에 적용하기

| 목적 | 시작할 곳 |
| --- | --- |
| ONNX, 설정, TensorBoard와 평가 결과 | [정책 폴더 구성](docs/DATA_GUIDE.md#정책-폴더) |
| CSV 한 개로 신호 분석 | [CSV 연결](docs/DATA_GUIDE.md#신호-csv) |
| URDF, 영상, 센서를 같은 시각에 보기 | [통합 실행 폴더](docs/DATA_GUIDE.md#통합-실행-폴더) |
| Python에서 새 실행 기록 남기기 | [Recorder](docs/DATA_GUIDE.md#recorder) |
| 본인 계정으로 링크 만들기 | [Vercel·Cloudflare R2 설정](docs/SHARING.md) |
| 실시간 데이터와 외부 뷰어 | [수신 형식](docs/LIVE_SOURCE_CONTRACT.md) · [이전 워크스페이스의 세부 예시](docs/WORKSPACE_HISTORY.md) |

실시간 수신과 외부 시뮬레이터는 해당 장비, SDK, 좌표·관절 매핑 등을 따로 준비해야 합니다. 과거 실험용 `tools/` 스크립트에는 원래 워크스페이스 경로가 있을 수 있습니다. 이 도구들은 기본 설치나 예제 실행에 필요하지 않습니다.

## 검증

```bash
.venv/bin/python -m pytest -q
node tools/check_analysis_logic.cjs
node --test share-viewer/storage-worker/worker.test.mjs
node --experimental-strip-types --test share-viewer/tests/playback.test.mjs
```

일부 검사는 별도 실물 기록이 없으면 건너뜁니다. 기존 공유본을 검사하는 선택 도구는 `CVR_AUDIT_RECORD_ID` 또는 `CVR_AUDIT_COURSE_ID`에 해당 테스트 자료의 ID가 필요합니다. 설치 확인에는 위 검사만 사용하세요.
