"""Register explicitly selected, existing real artifacts without changing originals."""
from pathlib import Path

from .core import Store
from .importer import import_bundle,import_csv
from .recordings import import_sensor_asset


def main():
    store=Store();home=Path.home()
    sources=[
        (home/'HandStand/artifacts/go2_handstand_sim2sim_v52_command_transition_model19098_2026-09-09','Go2 · V5.3 / 19098'),
        (home/'HandStand/artifacts/go2_handstand_v54_stair_reference_model7895_2026-10-06','Go2 · 계단 연구 / 7895'),
        (home/'CartpoleStudy/logs/rsl_rl/cartpole_centered_efficient/2026-07-27_16-08-20','Cartpole · centered efficient'),
    ]
    policies=[]
    for path,name in sources:
        if path.is_dir():
            policy=import_bundle(store,path,name);policies.append(policy)
            print(name,policy['id'],'model nodes',len((policy.get('model') or {}).get('nodes',[])),flush=True)
    baseline=next((p for p in policies if '19098' in p['name']),None)
    if baseline:
        trace=home/'HandStand_balance/experiments/go2_handstand_balance/counterbalance_long_runs/20260926_023925_counterbalance_MMZJ4Y/diagnostic_source_seed142/static_trace.csv'
        if trace.exists():
            run=import_csv(store,baseline['id'],trace,{'name':'플랫폼 평가 · seed 142','reward_semantics':'recorded_contribution',
                 'context':'플랫폼 평가 환경의 보상입니다. 원본 정책 학습 보상 설정과 다릅니다.','state_alignment':'pre_step_state_and_ensuing_transition_reward'})
            print('Platform trace',run['rows'],run['reward_residual_max'],flush=True)
        physical=home/'HandStand/artifacts/real_diagnostics/v53_pointlio_hold_active_unlimited_model19098'
        for path in sorted(physical.glob('*attempt1.csv')):
            run=import_csv(store,baseline['id'],path,{'name':'실기 telemetry · Point-LIO hold / attempt 1',
                 'context':'정책 순서(raw_action_policy)와 articulation 순서(*_art)는 다릅니다. 보상·카메라·라이다 원본은 미수집.',
                 'reward_semantics':'not_recorded'})
            print('Hardware trace',run['rows'],flush=True)
        elevation=home/'HandStand/artifacts/lidar_analysis/go2_handstand_flat_elevation/elevation_memory_map.npz'
        if elevation.exists():
            import_sensor_asset(store,baseline['id'],elevation,{'name':'라이다 고도 맵 · 별도 참고 capture',
                 'context':'별도 ROS bag에서 생성한 고도 맵입니다. 위 에피소드와 시간 정합되지 않았으며 actor 입력이 아닙니다.'})


if __name__=='__main__':main()
