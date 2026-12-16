# UI 틀 02 검증

2026-10-27. [플랜](UI_REDESIGN_PLAN.md) → [사전 비판·실화면 검토](UI_DESIGN_REVIEW.md) → 새 UI 구현 → 실제 데이터 검증 순서로 작업했다.

## 최종 구성

- **정책 구조:** 모델 / 입출력
- **실행 기록:** 신호 / 보상 / 센서
- **학습·평가:** 학습 / 평가

정책 목록과 영역은 왼쪽, 관련 탭과 실제 분석 내용은 본문에 둔다. node·source·config·evaluation record는 선택할 때만 연다. 긴 신호 목록은 검색형 선택 창으로 제공한다. 선택값은 범례/원본 표와 버튼의 선택 개수로 확인한다. 전체 overview와 고정된 footer timeline은 두지 않는다.

## 확인한 실제 사용 흐름

- 저장된 정책 3개에서 모델/설정/학습/실행 기록의 존재 유무에 맞는 화면.
- 키보드로 모델 연산 검색→상세→Escape→원래 항목 focus 복귀.
- 실제 플랫폼 step 230, 신호 검색·추가, 32개 보상, 공유된 env/episode/step, 보상 정의 상세.
- 재생/정지, 실제 하드웨어 CSV 전환, 원본 CSV 다운로드.
- 실제 Rerun elevation 참고 자료 표시. 정책 직접 입력/episode 정합으로 잘못 표시하지 않음.
- 실제 계단 800 learner update 기본 선택. elapsed_seconds로 전환해도 실제 metric이 기본 선택됨.
- 7개 평가 조건 분리, 키보드로 원본 결과 열기, 200행을 넘는 설정 차이 검색.
- 데이터 연결 dialog의 입력 autofocus, Tab 순환, Escape, trigger focus 복귀.
- 1440/1280/900/760/390px 화면의 페이지 가로 넘침 확인. 표는 필요하면 자체 가로 scroll을 허용.
- local Pretendard 로딩 확인. 검증 흐름 중 외부 HTTP 요청 없음.
- catalog/snapshot 일시 오류 후 재시도가 실제 자료를 다시 조회하도록 보완하고 복구 흐름 확인.
- TypeScript 검사 및 production build 성공. Vite JS chunk 크기 안내는 남아 있음.

원본 기록: `artifacts/ui-v2-browser-report.json`, `artifacts/ui-v2-recovery-report.json`, `artifacts/ui-v2-build.log`. 실행: 서버를 켠 뒤 `.venv/bin/python tools/verify_ui_v2.py`.

## 주요 글자 대비 실측

| 용도 | 전경 / 배경 | 대비 |
|---|---|---:|
| 본문 | #24262e / #ffffff | 15.09:1 |
| 보조 글자 | #656b79 / #ffffff | 5.34:1 |
| sidebar 보조 글자 | #656b79 / #f8f9fb | 5.07:1 |
| primary 버튼 | #ffffff / #5b50d6 | 5.89:1 |
| 활성 영역 | #4d43b7 / #eeedfa | 6.47:1 |
| IO node 보조 글자 | #656b79 / #f5f3fc | 4.86:1 |
| IO node shape | #696e7e / #f5f3fc | 4.62:1 |
| 표 header | #676e7b / #fafafb | 4.92:1 |

일반 텍스트 4.5:1 목표를 확인했다. screen reader 전체 시나리오, 모든 chart/canvas 색, 모든 플랫폼의 browser zoom까지 완전히 감사한 결과나 WCAG 전체 준수 인증은 아니다. 좁은 화면은 확대 시 reflow를 위한 참고 조건으로 검사했다.

## 실제 화면

- [모델](../artifacts/ui-v2-model.png)
- [입출력](../artifacts/ui-v2-inputs.png)
- [실행 신호](../artifacts/ui-v2-signals.png)
- [보상](../artifacts/ui-v2-rewards.png)
- [센서](../artifacts/ui-v2-sensors.png)
- [학습](../artifacts/ui-v2-training.png)
- [평가](../artifacts/ui-v2-evaluation.png)
- [모바일 신호](../artifacts/ui-v2-signals-mobile.png)
- [모바일 평가](../artifacts/ui-v2-evaluation-390.png)

## 이번 단계에서 확정하지 않은 것

현재 API는 실제 데이터를 표시하기 위한 임시 경계다. UI 호출은 `workspace.ts`에 모았고 화면은 구조/실행/결과 컴포넌트로 나눴다. backend/collector/원본 학습 정책의 로직은 변경하지 않았다. UI 틀이 준비됐다는 말이 실제 카메라/gradient/학습 live 연결이 완료됐다는 뜻은 아니다.

다음 내용 개선은 화면별로 진행한다: 입력 항목의 의미·순서와 모델 설명, 보상 항목 설명·소스, 학습 지표/평가 조건, 센서 metadata와 실제 수집 연결. 기존에 발견한 한글 그림 export 글꼴 문제는 backend export 단계의 별도 개선 항목이다.

기존 frontend source는 `artifacts/ui-v1-source.zip`에 보관했다. 임시 검증 서버는 작업 후 종료한다.

작업 종료 시 검증 서버 종료 및 8765 포트 비점유를 확인했다. 다시 열기: 프로젝트 폴더에서 `./start.sh --open`.
