# 관절 보완20: 통합 영상과 실제 MuJoCo 실행

## 통합 페이지

http://127.0.0.1:8765/?policy=c5b79c512eadb0d3988b&view=signals&page=67c49e08c1c245459f32

같은관절PPO20의순서고정32개와추가접촉진단case50을영상하나로연결했다.
25fps/2640프레임/105.6초이며재생·탐색·3D와신호가한시간축으로연결된다.
각시도는별도초기화다.하나의연속하강이나33개가독립추가평가라는뜻이아니다.
통합영상시간은물리시간이아니며원래case/정책step/물리시간을별도신호로보존한다.
사례간전환은관심시점으로이동할수있다.미수집case50입력은빈값으로남겼다.

기존개별영상/실행/페이지는삭제하지않고`개별 시도·비교 상세(원본 보존)`에정리했다.
기존80은다른정책이므로동일정책통합영상에섞지않았다.

## 직접 실행

```bash
bash /home/hyeon/HandStand/scripts/view_go2_single_step_joint20.sh
```

N:다음시도,Space:일시정지,Esc:종료.7cm/40cm/마찰.4이고평가와같은128환경을유지한다.
물리는실제nativeMuJoCo에서계산하고창은해당측정상태를표시한다.영상재생이나A단독출력이아니다.
계산량때문에물리시간보다느리게보일수있다.실기로봇/DDS연결은없다.

`--case 18`로시작하면같은평가의회복미충족사례를볼수있다.실행옵션은bash명령끝에추가한다.
성공case1과실패case18의실제새시뮬을헤드리스로검증했고,평가전체128상태/명령차0,
새국소교정실제활성및변경을확인했다.

검증기록:

- HandStand/logs/joint20_live_viewer_20261101/HEADLESS_12950000_case{1,18}.json
- artifacts/front-support-quality-20261101/CONSOLIDATED.json
- artifacts/front-support-quality-20261101/CONSOLIDATED_BROWSER.json

81.3%는고정관절20의원래전체128회복판정이다.이통합영상33개의통과비율이나
무미끄럼/부드러운착지/모든방향회복의성공률로바꾸어부르지않는다.
