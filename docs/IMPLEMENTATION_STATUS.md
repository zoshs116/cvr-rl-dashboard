# 상세 계획 대비 구현 현황

**현재 범위는 V9입니다.** [사용 가이드](V9_USAGE_GUIDE.md), [교체 계획](V9_RECORDING_REPLACEMENT_PLAN.md), [검증·비판 보고](V9_VALIDATION.md). 사용자가확정한실제7cm단차하나+하부평지에서최종정책을새실행해순차하강·회복성공/양발지지실패·자세이탈2개를등록했다. 이전7895촬영방식과같이좌우색·탑뷰·1배속/0.5배속을제공한다. 센서3D는같은맵·Go2URDF·실제높이입력을world좌표로함께표시한다. V8데이터상태/확대/학습개선은유지한다. 아래표와V4초기설계는이력이며실물실시간수신은별도다.

2026-10-17. 원래 설계: `/home/hyeon/rl-policy-inspector-plan/IMPLEMENTATION_PLAN.md`.

현재 결과는 실제 파일을 가져와 사용할 수 있는 로컬 앱입니다. 설계 문서의 모든 조건부 기능과 장기 부하 검증이 완료된 상태는 아닙니다.

| 단계 | 구현·검증한 범위 | 남아 있는 범위 |
|---|---|---|
| P00 호환성·인벤토리 | 실제 3개 프로젝트, SDK/viewer 0.39.0 일치, lock, 독립 환경 | 모든 역사적 runtime 버전 입증, 장시간/대용량 clock 시험 |
| P01 데이터 계약 | schema v1 recording, env/episode/update 분리, source/role/tolerance, null 처리 | 전체 공개 JSON Schema, migration/validator CLI, clock mapping |
| P02 기존 import | ONNX·YAML/JSON·CSV·TB·평가·NPZ, SQLite, SHA256 | 모든 logger/모델 형식, 변하는 TB 파일 증분 tail |
| P03 backend | Parquet, snapshot/signals/events/sensors/export, source 경계 | 구간 인덱스/장기 데이터 query 최적화, crash 복구 도구 |
| P04 collector | bounded queue, atomic chunks, 선택 hooks, Isaac Lab helper, CPU 비간섭 대조 | 실제 학습 삽입·GPU/Isaac Lab 부하·RNN lifecycle 검증 |
| P05 shell | 정책 검색, 6탭, 실행/env/episode/step, 키보드·재생·live-follow | URL deep-link/back 전체 상태, 모바일·200% 확대 완전 검수 |
| P06 구조·입출력 | 실제 ONNX 모듈/연산/연결·가중치 표본, 관측/action/deploy 설정, 원본 신호 | critic 실행 graph·normalizer snapshot·동적 trace·호환 정책 출력 대조 |
| P07 보상·학습 | 실제 최종 기여도·합계 잔차·설정·아카이브 소스, learner update vs elapsed time | 명시적 versioned algorithm formula registry·기호별 runtime 연결 |
| P08 센서 | 실제 Rerun 임베딩, image/depth/scan/cloud/elevation, 역할/경계/tolerance | 실제 camera 데이터·ROS bag 일반 bridge·움직이는 다중센서 왕복 clock 시험 |
| P09 에피소드 | env/episode 선택·표본수·step 재생·기록된 event 이동 | 전체 에피소드 요약 return/길이·best/worst/median 순위·실패 필터 |
| P10 평가·export | checkpoint/조건별 seed 표, config diff, 원본 ZIP·SVG/PDF/PNG | 독립 training run CI·자동 비교 조건 검사·선택 구간 영상 |
| P11 live | opt-in 기록의 새 chunk/새 필드 추가, follow·drop/오류/용량 상태 | 원격 streaming/backpressure 프로토콜·자동 환경 연결 |
| P12 검수 | 15개 테스트·CPU hook 동일성·실제 브라우저·해시·API 측정 | 실제 대상 실행의 overhead/장기 fault/recovery·전체 접근성 감사 |
| P13 패키지 | 별도 venv/lock·build·CLI·start/stop/status·문서 | 다른 새 PC 설치 검증·일반 배포 패키지 |

다음 실제 학습 연결은 새 실행 폴더에 기존 계산 결과만 기록하는 방식으로 진행합니다. 기존 실행 코드를 바꾸거나 로봇을 켜는 단계는 현재 앱 설치에 포함하지 않았습니다.

## 레퍼런스를 실제로 쓴 범위

- Rerun은 참고 그림이 아니라 **실제 OSS SDK와 Web Viewer**를 임베딩했습니다. 양쪽 모두 0.39.0입니다.
- React Flow는 실제 모델 graph renderer, ECharts는 실제 신호/학습 차트, KaTeX는 검증된 수식, Matplotlib는 export에 사용했습니다.
- VISITOR/DRLViz의 연결된 선택 상태·시간축 탐색과 RL Episode Inspector의 recorder/recording/viewer 분리 원칙을 설계 참고했습니다. 이 프로젝트들의 코드를 fork했거나 정확히 같은 의존성·내부 구현을 채택했다고 주장하지 않습니다.
- Netron, rliable, ROS는 현재 실행 의존성에 넣지 않았습니다. Netron의 노드→속성 패턴과 센서 message 의미를 참고했습니다. 독립 training seed가 없는 자료에 rliable CI를 억지로 적용하지 않았습니다.
- FastAPI + React/TypeScript/Vite라는 전체 조합은 이 로컬 데이터와 운영 환경에 맞춘 구현 선택입니다. 모든 RL 레퍼런스가 이 스택이라는 뜻은 아닙니다.

공식 출처 링크와 당시 확인 한계는 설계 패키지의 `REFERENCES.md`에 보관합니다.

## 2026-10-27 UI 틀 재설계

6개 큰 탭과 여러 카드 대신 **정책 구조 / 실행 기록 / 학습·평가** 3개 영역과 관련 탭으로 UI를 다시 구성했다. 로컬 Pretendard·공통 토큰·검색형 신호 선택·선택 시 여는 상세·문서 흐름 안의 재생 조작을 적용했다. 화면과 API 호출 경계를 분리했으며 backend/collector와 원본 학습 정책은 수정하지 않았다. 기존의 200행 UI 설정 비교 제한은 검색 가능한 전체 응답 표시로 대체했다.

[플랜](UI_REDESIGN_PLAN.md), [사전 비판과 실화면 개선](UI_DESIGN_REVIEW.md), [실제 화면과 검증](UI_V2_VALIDATION.md).
