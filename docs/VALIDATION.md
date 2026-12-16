# 실제 구현 검증 — 2026-10-17

이 보고서는 `/home/hyeon/policy-inspector`의 현재 구현에 해당합니다. 설계 그림의 합성 예시는 실제 catalog에 넣지 않았습니다.

## 확인한 결과

- 독립 Python 환경, TypeScript 검사 및 Vite production build 성공. npm lock과 Python lock 보관.
- 데이터/API 통합 테스트 **15개** 통과. 환경·에피소드 분리, 결측 보상, 시간 축 분리, 안전한 YAML, 소스 경로 경계, 원본 값 export, live append·필드 추가·중복 import 방지, camera/depth/scan RRD 생성, 문자열/함수명 설정 비교 등을 확인.
- PyTorch CPU fixture의 collector 활성/비활성 비교: output, RNG, BatchNorm buffer, gradient가 정확히 같고 종료 후 hook 제거. 실제 Isaac Lab 정책이나 GPU 실행에서의 성능 검증을 대체하지 않음.
- Chromium 실제 앱: 19098 구조/실기 telemetry/32개 보상, 7895의 800 learner update 및 7개 평가 조건 그룹, 실제 elevation Rerun 렌더링, ZIP 다운로드 성공. 페이지 JavaScript 오류 없음. 1440/1280/900px에서 페이지 가로 넘침 없음.
- 가져온 원본 모델·설정·CSV·JSON·NPZ **57개**의 현재 SHA256이 등록 당시와 일치. 전체 원본 저장소의 모든 파일 diff를 확인했다는 의미는 아님.

## 이 PC의 API 측정

실제 플랫폼 평가의 env 1 / episode 0 / 1,300행, 순차 loopback HTTP 요청. 각 endpoint 5회 warmup 후 40회 측정. 웹서버와 viewer 데이터 query의 시간이며 GPU 수집 부하가 아님.

| 조회 | p50 | p95 |
|---|---:|---:|
| 원본 snapshot | 5.88 ms | 10.15 ms |
| 신호 3개 | 11.83 ms | 15.75 ms |

Parquet live 기록은 이전 파일을 다시 쓰지 않고 새 part만 추가함을 검사했습니다. 대형 장기 기록의 전체 구간 조회 성능이나 장시간 메모리 안정성까지 측정하지 않았습니다.

## 실제 화면

- [구조·신호·보상](../artifacts/actual-structure.png)
- [항목별 보상](../artifacts/actual-rewards.png)
- [Rerun 라이다 참고 capture](../artifacts/actual-sensors.png)
- [학습](../artifacts/actual-training.png)
- [조건별 평가](../artifacts/actual-evaluation.png)
- [1280px 화면](../artifacts/actual-1280.png)

## 검증 기록과 재실행

- `artifacts/browser-report.json`, `artifacts/local-verification.json`, `artifacts/torch-verification.json`, `artifacts/build.log`
- `.venv/bin/python -m pytest -q`
- 서버 실행 후 `.venv/bin/python tools/verify_browser.py`
- 서버 실행 후 `PYTHONPATH=. .venv/bin/python tools/measure_local.py`
- PyTorch가 있는 환경에서 `PYTHONPATH=. python tools/verify_torch_capture.py`

마지막 검사는 설치된 Isaac Lab conda 환경의 Python/PyTorch를 읽어서 CPU fixture만 실행했습니다. 패키지나 기존 학습 소스를 변경하지 않았습니다. 브라우저 센서 렌더링은 headless software WebGL에서 확인했습니다. 테스트 도구의 Starlette/httpx deprecation warning과 Vite의 큰 JS chunk 안내가 남아 있으나 테스트·빌드는 성공했습니다.

## 정확성 경계와 남은 일

1. 과거 로그에 없는 consumed input, camera, activation/gradient는 미수집. 카메라 지원은 격리 fixture의 RGB/depth 기록과 RRD 생성으로 확인했고 실제 카메라 자료는 확보하지 않았습니다.
2. 라이다 elevation map은 별도 참고 capture입니다. 19098의 같은 episode나 actor 직접 입력으로 표현하지 않았습니다. privileged simulator terrain과도 구분합니다.
3. 센서 매칭은 같은 env/episode의 명시적 step/tolerance 기준입니다. timestamp/calibration은 보존하지만 다른 clock 간 자동 보정은 지원하지 않습니다. Rerun time setter/event 연결은 구현했으나 움직이는 실제 다중 센서 기록의 왕복 시간 동기화는 미검증입니다.
4. 기존 Isaac Lab/RSL-RL 실행에 자동 삽입하지 않았습니다. collector 연결은 문서의 명시적 호출 방식이며 GPU sync·반복 호출 layer·여러 training worker·실제 reset 경계는 대상 실행에서 별도 확인해야 합니다.
5. SQLite/Parquet·수집기 용량 상한과 오류 처리는 구현했습니다. 실제 디스크 가득 참, 비정상 전원 종료, 수 시간 고속 센서 수집의 부하·복구 시험은 남아 있습니다.
6. 평가 seed를 독립 training seed로 세지 않습니다. 같은 checkpoint/task/물리 조건/파일 그룹만 묶고, 확인되지 않은 training CI를 만들지 않습니다. JSON에 없는 평가 설정은 미확정입니다.
7. ONNX export 구조와 초기화 텐서 수를 표시합니다. 원본 모델 전체의 trainable parameter 수, critic 학습 그래프, 동적 실행 경로를 복원했다고 주장하지 않습니다.
8. 수식은 검증 가능한 보상 집계와 보존된 함수 코드를 우선 제공합니다. 임의 알고리즘의 손실·target 수식을 자동 생성하지 않습니다.
9. 앱은 localhost에서 실행하며 센서 엔진/WASM도 로컬 빌드에서 로드합니다. 원본 프로젝트에 쓰는 기능·로봇 제어·클라우드 게시 기능은 없습니다.

상세 계획 대비 상태는 [구현 현황](IMPLEMENTATION_STATUS.md)에 별도로 관리합니다.
