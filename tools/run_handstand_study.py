"""Serial evaluation queue; never stop or alter unrelated training processes."""
import json
import subprocess
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
STUDY=ROOT/'data/studies/handstand-versions-20261113'
PYTHON='/home/hyeon/HandStand/.venvs/mjlab_isaac_repro_120/bin/python'
manifest=dict(name='한 단 하강 · 연결 PPO120 / source250',
    frozen_versions=['ppo120','source250'],heights_cm={'ppo120':[7],'source250':[7,8,9]},
    groups=[{'n':64,'offset':83713000},{'n':64,'offset':83714000}],
    trials_per_condition=128,early_reset=False,training_updates=0,
    criterion='settled_functional_then2s',
    success_definition='실제 반대발 지지·순차 하강 → 진입 후 4.5초 안에 1초 회복 → 추가 2초 지지 보존',
    full_horizon_s=25,FixStand_s=3,friction=.4,edge_x=.5,upper_width_m=1.5,
    lower_floor='단차 하나 뒤 무한 평지',physics_dt=.002,control_dt=.02,
    comparison_scope='두 전체 실행 시스템의 비교. CPU float64 / GPU Warp float32와 지원 명령 차이 포함. 가중치만의 인과 비교 아님.',
    steps=['고정 원본 해시 확인','짧은 수집 경로 검사','각 조건 새128회 평가·원본 궤적 보존',
           '전체 궤적으로 공통 성공 판정·온라인 교차검증','같은 평가에서 성공·실패 장면 선택',
           '별도 display-only MuJoCo로 전체 구간 렌더링·프레임 검사',
           '정책 버전2개·조건 장면8개를 페이지 하나에 등록','학습·평가 성공률 비교·원본 근거 연결',
           '일반/확대 화면 선택기·영상/신호/센서 동기화·관절 확인·원본 보존 검사'])
STUDY.mkdir(parents=True,exist_ok=True)
(STUDY/'PLAN.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
for version,cm in [('ppo120',7),('source250',7),('source250',8),('source250',9)]:
    for offset in [83713000,83714000]:
        dest=STUDY/'evaluation'/f'{version}_{cm:02d}_{offset}'
        if (dest/'COMPLETED.json').exists():continue
        # The first source250 cell may already be running as a pilot batch.
        if dest.exists():
            while not (dest/'COMPLETED.json').exists():
                if time.time()-dest.stat().st_mtime>3600:raise RuntimeError(f'Incomplete existing cell: {dest}')
                time.sleep(10)
            continue
        with (STUDY/f'{version}_{cm:02d}_{offset}.log').open('w') as log:
            subprocess.run([PYTHON,'-u',str(ROOT/'tools/evaluate_handstand_versions.py'),
                '--version',version,'--height',str(cm/100),'--offset',str(offset),'--n','64'],
                cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
        print('COMPLETED_CELL',version,cm,offset,flush=True)
print('ALL_EVALUATIONS_COMPLETE',flush=True)
