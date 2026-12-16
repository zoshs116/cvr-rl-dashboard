"""Frozen complete runtimes, fresh starts, single-drop study; never hardware control.

Each worker owns its output directory. All 2 ms scoring intervals and 50 Hz
display/input samples are retained, including failed episodes through 25 s.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

APP=Path(__file__).resolve().parents[1]
RESEARCH=Path('/home/hyeon/HandStand')
sys.path.insert(0,str(RESEARCH/'scripts/analysis'))
STUDY=APP/'data/studies/handstand-versions-20261113'
OLD=RESEARCH/'logs/A_local_process_connection_20261015/connected_process_memory_focused_pilot/PPO/update_120.pt'
NEW=RESEARCH/'logs/mjlab_common_height_long_20261109/fresh_runs/from_P128_001/attempts/long_attempt01/updates_0250.pt'
EXPECTED={'ppo120':'323bb43fc4a7dfd35141bdcba9299fcd5bf1f72e1b5b530721a0817c0533f907',
          'source250':'ac6b5d5d472f127878b365fca3667b67122f163572a99e5ac598f205f543bd61'}

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def write(path,obj):
    def convert(x):
        if isinstance(x,np.ndarray):return x.tolist()
        if isinstance(x,np.generic):return x.item()
        if isinstance(x,Path):return str(x)
        raise TypeError(type(x).__name__)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=convert,allow_nan=False))

def clean_environment():
    # Do not inherit ad hoc experiments from an interactive shell.
    for key in list(os.environ):
        if key.startswith('GO2_'):os.environ.pop(key)
    os.environ['OMP_NUM_THREADS']='4'
    os.environ['MKL_NUM_THREADS']='1'

def legacy(a,out):
    import torch
    # The legacy analysis imports ONNX Runtime. Use the already installed
    # legacy dependencies after this worker's pinned torch/mjlab packages.
    sys.path.append('/home/hyeon/miniconda3/envs/env_isaaclab/lib/python3.11/site-packages')
    from compare_go2_presentation120_event80 import PresentationRuntime,DEVICE_PORTS
    from go2_current_tread_recovery import FIX,POLICY
    torch.set_num_threads(1)
    # bridge() installs only the frozen one-step settings. Load the local
    # getter-only build so the original full physics/controller is unchanged.
    os.environ['GO2_RECOVERY_FULL_START']='1'
    os.environ['GO2_SINGLE_PHYSICAL_TREAD']='.4'
    os.environ['GO2_SINGLE_HEIGHT']='.07'
    os.environ.pop('GO2_SINGLE_SUPPORT_COMMAND',None)
    spec=importlib.util.spec_from_file_location('go2_native_recovery_ppo_bridge',STUDY/'native/bridge.so')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    scene=RESEARCH/'logs/true_single_drop_review_20261101/map/scene.xml'
    deploy=scene.with_name('deploy.yaml')
    b=module.Bridge(str(scene),str(deploy),str(FIX),str(POLICY),a.n,a.offset,False)
    obs=b.reset().copy();s=b.recovery_measurements().copy();m=b.mechanical().copy()
    rt=PresentationRuntime(obs,s,m)
    b.deliberate_recording(True)
    data={k:[] for k in ['states','mechanical','obs','action','input_pose','grid_world','grid_reference','scope']}
    high=[];live=np.ones(a.n,bool)
    for tick in range(a.ticks+1):
        telemetry=b.dashboard_telemetry()
        for k,v in dict(states=s,mechanical=m,obs=obs,**{k:telemetry[k] for k in ['input_pose','grid_world','grid_reference']}).items():data[k].append(v.copy())
        if tick==a.ticks:break
        with torch.inference_mode():action=rt.command(obs,s,m,b.source_actions().copy(),live)
        data['action'].append(action.copy());data['scope'].append(rt.o.event.copy())
        obs=b.step_course(action)['obs'].copy();s=b.recovery_measurements().copy();m=b.mechanical().copy()
        high.append(b.deliberate_substeps().copy())
        rt.p.update(s,m[:,[50,47]].copy())
        if tick%100==0:print('EVAL',a.version,a.height,a.offset,tick,flush=True)
    data={k:np.asarray(v) for k,v in data.items()}
    data['high']=np.concatenate(high,axis=1)
    # Same geometric state layout is used for the display-only renderer.
    data['ledger']=np.transpose(data['states'][1:,:,:3],(0,1,2))
    data['changed_cases']=rt.changed_cases
    write(out/'RUNTIME.json',dict(backend='MuJoCo 3.3.6 CPU float64',scene=str(scene),deploy=str(deploy),
        full_stack=True,original_support_command=True,device_only_ports=DEVICE_PORTS,
        hashes={str(p):sha(p) for p in [OLD,FIX,POLICY,scene,deploy]},supplementary_changed_cases=rt.changed_cases))
    return data

def recent(a,out):
    import torch
    import mujoco
    from tensordict import TensorDict
    from mjlab.envs import ManagerBasedRlEnv
    from go2_mjlab_support_context_v21 import environment
    from work_go2_mjlab_space_v27 import actor_from
    import go2_mjlab_isaac_task as port
    torch.set_num_threads(4)
    old_warm=port.warm_states
    def warm(model,n,seed,native_initials=False):return old_warm(model,n,a.offset,True)
    cfg=environment(a.n,enabled=False,seed=0,evaluation_heights=tuple([a.height]*a.n))
    cfg.terminations.pop('physical_task_terminal')
    # Avoid the 22 s reset on the last frame, retain the final failed/successful
    # physical state. The policy horizon and score remain exactly 25 s.
    cfg.episode_length_s=22.1
    class SafeEnv(ManagerBasedRlEnv):
        @torch.inference_mode()
        def reset(self,*args,**kw):return super().reset(*args,**kw)
        @torch.inference_mode()
        def step(self,action):return super().step(action)
    port.warm_states=warm
    try:env=SafeEnv(cfg,'cuda:0')
    finally:port.warm_states=old_warm
    term=env.action_manager.get_term('isaac_residual');rec=env.scene['passive_intervals']
    try:
        obs,_=env.reset();actor=actor_from(obs,env.device)
        blob=torch.load(NEW,map_location=env.device,weights_only=False)
        actor.load_state_dict(blob['actor_state_dict'],strict=True);actor.eval().requires_grad_(False)
        term.prefix_module=actor.frozen_pre
        frozen={k:v.cpu().clone() for k,v in actor.state_dict().items()}
        mujoco.mj_saveModel(env.sim.mj_model,str(out/'physics.mjb'))
        (out/'display.xml').write_text(port.archived_spec(a.height).to_xml())
        data={k:[] for k in ['qpos','qvel','obs','residual_obs','input_pose','action','ledger','target','command_gain']}
        highs=[]
        with torch.inference_mode():
            for tick in range(a.ticks+1):
                data['qpos'].append(env.sim.data.qpos.cpu().numpy().copy())
                data['qvel'].append(env.sim.data.qvel.cpu().numpy().copy())
                data['obs'].append(term.current_obs.cpu().numpy().copy())
                data['residual_obs'].append(obs['actor'].cpu().numpy().copy())
                data['input_pose'].append(term.last_input[:,np.r_[28:31,24:28]].copy())
                data['target'].append(term.target.cpu().numpy().copy())
                data['command_gain'].append(term.c2_gain.cpu().numpy().copy())
                if tick==a.ticks:break
                action=actor(TensorDict(obs,batch_size=[a.n]))
                data['action'].append(action.cpu().numpy().copy())
                obs,*_=env.step(action)
                highs.append(rec.values.cpu().numpy().copy());data['ledger'].append(term.ledger.copy())
                if tick%100==0:print('EVAL',a.version,a.height,a.offset,tick,flush=True)
        data={k:np.asarray(v) for k,v in data.items()};data['high']=np.concatenate(highs,axis=1)
        data['online_success']=term.monitor.core.success.copy()
        assert all(torch.equal(v,actor.state_dict()[k].cpu()) for k,v in frozen.items())
        # qpos names/addresses retained for exact SDK display, no physics replay.
        write(out/'RUNTIME.json',dict(backend='MuJoCo-Warp via mjlab 1.2.0 GPU float32',
            source=str(NEW),source_sha256=sha(NEW),joint_names=port.SDK_JOINTS,
            qpos_addresses=term.qs,qvel_addresses=term.vs,full_stack=True,
            parent_config=str(term.frontend_config),parent_config_sha256=sha(term.frontend_config),
            horizon_reset_extended_only=True,actor_unchanged=True,training_updates=0))
        return data
    finally:term.frontend.close();env.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('--version',choices=['ppo120','source250'],required=True)
    p.add_argument('--height',type=float,required=True);p.add_argument('--offset',type=int,required=True)
    p.add_argument('--n',type=int,default=64);p.add_argument('--ticks',type=int,default=1100);p.add_argument('--technical',action='store_true')
    a=p.parse_args();clean_environment()
    assert a.height in [.07,.08,.09] and (a.version!='ppo120' or a.height==.07)
    path=OLD if a.version=='ppo120' else NEW;assert sha(path)==EXPECTED[a.version]
    out=STUDY/('technical' if a.technical else 'evaluation')/f'{a.version}_{round(a.height*100):02d}_{a.offset}'
    out.mkdir(parents=True,exist_ok=False);start=time.monotonic()
    write(out/'PLAN.json',dict(**vars(a),source=str(path),sha256=sha(path),new_optimizer_updates=0,
        physical_start_s=3.,physical_end_s=3+a.ticks*.02,physics_dt=.002,control_dt=.02,
        early_success_reset=False,early_failure_reset=False,selection_filter=False))
    data=legacy(a,out) if a.version=='ppo120' else recent(a,out)
    np.savez_compressed(out/'TRAJECTORY.npz',**data)
    from go2_mjlab_height_task import ParameterizedScorer
    from go2_mjlab_recovery_scoring import adapt_trace
    scorer=ParameterizedScorer();rows=[]
    for i in range(a.n):
        h=np.asarray(data['high'][i],np.float64).copy()
        # Use one pure physical scoring contract for both complete runtimes.
        ledger=data['ledger'][:,i]
        s,m=adapt_trace(h,ledger,height=a.height)
        row=scorer.score(a.height,i,s,m,h,'single')
        row.update(height_m=a.height,case_id=a.offset+i,native_rng_seed=1000+a.offset+i)
        rows.append(row)
    if a.version=='source250' and a.ticks==1100:
        assert np.array_equal([r['metrics']['settled_functional_then2s'] for r in rows],data['online_success'])
    rates={key:sum(bool(r['metrics'][key]) for r in rows) for key in rows[0]['metrics']}
    write(out/'RESULT.json',dict(version=a.version,height_m=a.height,offset=a.offset,n=a.n,
        rows=rows,counts=rates,source_sha256=sha(path),seconds=time.monotonic()-start,
        criterion='settled_functional_then2s',no_training=True,technical_only=a.technical))
    assert sha(path)==EXPECTED[a.version]
    write(out/'COMPLETED.json',dict(seconds=time.monotonic()-start,counts=rates))
    print('DONE',str(out),rates,flush=True)

if __name__=='__main__':main()
