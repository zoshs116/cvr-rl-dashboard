# UI 틀 재설계 플랜

작성: 2026-10-27. 이 플랜과 사전 비판 검토를 먼저 완료한 뒤 UI 작업에 들어간다.

## 목표와 이번 단계

정책을 선택하고, 확인하려는 내용을 찾고, 필요한 상세만 연다. 처음에는 한 화면에서 한 가지 분석에 집중한다. 글꼴·간격·색·버튼·표·그래프가 하나의 제품처럼 보이도록 만든다.

이번 산출물은 실제 데이터를 연결한 새 UI 틀, 디자인 토큰과 재사용 컴포넌트, 화면별 내용 배치다. 새 RL 수집/학습 로직이나 원본 정책 코드는 다루지 않는다. 현재 API를 경계로 화면과 데이터 호출을 분리해 다음 단계에서 더 간단한 데이터 로직으로 교체할 수 있게 한다. 기존 backend를 최종 구조로 확정하는 뜻은 아니다.

## 직접 확인한 레퍼런스와 채택 범위

- Linear: https://linear.app/now/behind-the-latest-design-refresh — 본문 중심의 hierarchy, 낮은 탐색 영역의 시각적 무게, 적은 아이콘·구획선. 업무 관리 기능은 가져오지 않는다.
- Netron: https://github.com/lutzroeder/netron — 큰 모델 canvas와 선택 시 여는 속성. 기존 색/노드 전체를 그대로 복사하는 대신 선택→상세 원칙을 따른다.
- Aim: https://aimstack.readthedocs.io/en/latest/ui/pages/explorers.html — 필요한 metric을 검색·추가하고 chart와 원본 context table로 확인. 복잡한 query builder를 기본 화면에 두지 않는다.
- Pretendard: https://github.com/orioncactus/pretendard — 한글/영문에 같은 인상을 주는 글꼴. 공식 배포 font와 OFL 라이선스를 로컬에 포함한다.

## 정보 구조

왼쪽에는 정책 목록과 세 가지 분석 영역만 둔다. 선택한 영역 안에 2–3개의 관련 탭이 나타난다.

| 분석 영역 | 내부 탭 | 첫 화면의 주 내용 |
|---|---|---|
| 정책 구조 | 모델 / 입출력 | 실제 모델 연결도 또는 관측·행동 명세 |
| 실행 기록 | 신호 / 보상 / 센서 | 선택한 실행과 env/episode의 신호, 보상 기여도, 실제 센서 원본 |
| 학습·평가 | 학습 / 평가 | 수집된 학습 지표 또는 조건별 평가 결과 |

카드형 overview는 추가하지 않는다. 정책명, 입력/출력, 알고리즘은 공통 header의 간단한 metadata로 충분하다. 탭을 줄이기 위해 서로 다른 시간축을 같은 chart로 합치지 않는다.

## 화면과 상태의 규칙

1. 정책 이름과 현재 영역을 항상 확인할 수 있다. 영역 이동 때 관련 내부 탭의 마지막 선택을 기억한다.
2. 실행 기록은 실행/env/episode 선택을 한 줄로 묶는다. 재생은 그래프 아래의 문서 흐름 안에 두어 내용을 가리지 않는다.
3. 모델은 기본 canvas 하나. 노드를 선택하면 상세를 연다. 노드 클릭의 대안으로 검색 가능한 연산 목록을 제공한다.
4. 신호 선택은 검색 가능한 dialog로 연다. 선택 신호는 chip으로 노출하고 기본 2개, 최대 6개로 제한한다. 서로 다른 신호는 각자의 y축을 유지한다.
5. 원본 값 표는 기본 선택한 신호만 보여준다. 전체 신호는 명시적으로 펼친다.
6. 보상은 실행 값/저장 정의를 구분한다. 코드와 긴 설정은 항목 선택 또는 접힌 상세에서만 연다. reward source가 없으면 생성하지 않는다.
7. 센서는 별도의 센서 자료 선택을 제공한다. 별도 reference를 같은 episode에 연결된 것처럼 표시하지 않는다. 센서 없는 정책은 간단한 빈 상태를 보여준다.
8. 학습 metric 기본 선택은 실제 tag에서 고른다. update와 elapsed_seconds를 구분한다.
9. 평가에서는 조건/지표를 먼저 선택한다. 표의 각 기록을 키보드로 열 수 있어야 한다. 설정 비교와 원본 protocol은 요청할 때만 연다.
10. 각 화면에 직접 필요한 actions만 둔다. 경로·hash·전체 JSON·수집 상태는 정책 정보/상세 안에 둔다.
11. import dialog는 실제 import를 유지한다. 데이터가 없는 기능에 합성 화면이나 동작 없는 버튼을 넣지 않는다.

## 디자인 시스템

- **글꼴:** 로컬 Pretendard Variable. 본문 14px, 표/보조 정보 13px, 화면 제목 25px, section 16px. 12px 미만의 핵심 정보 금지. 숫자는 tabular numerals.
- **색:** 흰 본문, 거의 흰 회색 탐색 영역, 짙은 회색 글자. 보라색 accent 하나를 선택/primary/focus에 제한. success와 missing은 텍스트를 함께 표시.
- **버튼:** 작은 둥근 모서리 6–8px. 기본 높이 40px, mobile 주요 조작 44px. 아이콘 버튼에도 label과 tooltip. 가득 찬 primary button은 주요 연결 action 하나에만 사용.
- **간격:** 4/8/12/16/24/32px. padding 28–32px desktop, 16px narrow. 적은 border와 제한된 shadow.
- **표:** 간결한 header, numeric 오른쪽 정렬, 긴 이름 줄바꿈/전체 보기. row 전체 click만 강요하지 않는다.
- **차트:** 제품과 같은 글꼴·팔레트. grid와 축은 약하게, 원본 값은 진하게. 결측 연결 금지, 독립 축, 원본 값 표 제공.
- **상태:** loading/수집 없음/조회 오류 구분. 짧은 문장과 필요한 다음 action 하나. 과도한 항상 켜진 정보 banner 제거.

## 사전 비판 검토와 수정

`UI_DESIGN_REVIEW.md`의 R01–R10 검토를 먼저 반영한다. 두 단계 탐색으로 실제 찾기 어려워지지 않는지, 상세를 숨기다 중요한 맥락까지 지우지 않는지, 작고 연한 UI가 가독성을 해치지 않는지를 우선 점검한다.

## 구현 순서

1. **계획 완료:** 이 문서와 사전 비판 검토 완료. 화면별 포함/접힘/누락 상태 결정.
2. **기반:** 기존 frontend source를 별도 backup. 로컬 font/license, color/spacing/type tokens, Button/Dialog/Empty/Section/Select/Download 컴포넌트.
3. **shell:** 정책 목록, 3개 영역, 관련 tabs, 공통 header, 모바일 navigation. 실제 catalog 연결.
4. **내용 틀:** 모델/입출력, 신호/보상/센서, 학습/평가를 각각 새 layout으로 연결. 상태와 API 경계를 별도 hook으로 단순화.
5. **관찰·보완:** 실제 화면에서 여백·정보량·글자·긴 이름·빈 상태를 보고 수정. 계획에서 예쁘다고 판단한 것과 실제 관찰을 구분해 남긴다.
6. **검증:** TypeScript/build, 실제 데이터 브라우저 흐름, 정책/탭 전환, import dialog focus/Escape, signal 검색/선택, snapshot/재생, sensor, evaluation/export, keyboard model 대안.
7. **반응형/접근성:** 1440/1280/900/760/390px, 200% 확대에 해당하는 좁은 layout, 텍스트 대비, focus, reduced motion, keyboard. 전체 화면 가로 overflow와 내용 가림 확인.
8. **인계:** 완성된 실제 screenshot·검토 결과·남은 내용 개선 항목을 보고. 이전 요청대로 검증 후 preview 서버는 종료하고 재실행 방법을 남긴다.

## 완료 기준과 다음 단계

- 실제 3개 정책에서 핵심 영역을 찾을 수 있고 서로 다른 기록이 섞이지 않는다.
- 원본 데이터 기반의 기존 조회/다운로드를 새 UI에서 사용할 수 있다.
- 키보드로 정책/영역/탭/상세/dialog를 이동·닫을 수 있다. canvas에만 조작을 의존하지 않는다.
- placeholder 기능·합성 지표·자동 실시간 연결 주장이 없다.
- 새 화면의 주요 텍스트와 상태 색은 대비를 측정한다. 이는 WCAG 전체 인증을 의미하지 않는다.
- 이후 개선 순서는 실제 사용 검토 후 정한다: 입력 의미와 구조 → 보상 설명 → 학습/평가 내용 → 실제 센서/수집 연결과 데이터 로직 단순화.

접근성 근거: https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html 및 https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html. 일반 텍스트 대비 4.5:1을 목표로 삼고 최소 기준보다 넓은 주요 조작 영역을 사용한다.

## 실행 결과

계획과 사전 검토 후 UI 틀을 구현하고 실제 화면 검토에 따라 보완했다. 결과: [검증 보고](UI_V2_VALIDATION.md). 선택 신호 chip은 첫 실제 화면에서 범례와의 중복을 확인해 선택 개수 + 범례/원본 표로 바꿨다. 다음 단계는 틀을 다시 늘리는 작업보다 화면별 내용의 의미와 데이터 로직을 순서대로 개선하는 것이다.
