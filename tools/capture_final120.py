"""Fresh native MuJoCo runs of the frozen full final stack; app-owned outputs."""
import os
os.environ['PYTHONDONTWRITEBYTECODE']='1'
os.environ['GO2_RECOVERY_FULL_START']='1'
for key in list(os.environ):
    if key.startswith(('GO2_COMMAND_','GO2_RESPONSE_','GO2_GAP_')) or key in ('GO2_COURSE_PHYSICAL_PRECONTACT','GO2_NATIVE_CURRENT_PD','GO2_NATIVE_CURRENT_SENSORS'):
        os.environ.pop(key)
from pathlib import Path
import sys,json,importlib.util,hashlib,time
import numpy as np
import torch
ROOT=Path(__file__).resolve().parents[1]
RESEARCH=Path('/home/hyeon/HandStand')
sys.path.insert(0,str(RESEARCH/'scripts/analysis'))
import evaluate_go2_finalist_five_arrival as final
from audit_go2_single_tread_success_states import replay

OUT=ROOT/'data/captures/final120-20261028'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    global OUT
    verify='--verify-original' in sys.argv
    actual_capture=OUT
    if verify:OUT=ROOT/'artifacts/final120-original-bridge-parity'
    OUT.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(1);torch.backends.cuda.matmul.allow_tf32=False
    checkpoint=final.CHECKPOINT
    assert sha(checkpoint)=='323bb43fc4a7dfd35141bdcba9299fcd5bf1f72e1b5b530721a0817c0533f907'
    manifest=json.loads((RESEARCH/'logs/7895_A_matched_lengths_20261013/actual3/MANIFEST.json').read_text())
    assert sha(manifest['scene'])==manifest['scene_sha256'] and sha(manifest['deploy'])==manifest['deploy_sha256']
    actor,fit,r=final.load_actors();contract=final.cpu_contract(actor)
    prepare=final.cpu_copy(final.local.prepare);Runtime=final.cpu_copy(final.whole.ActualSecondRuntime)
    Route=final.cpu_copy(final.pilots.ActorRoute)
    source_paths=[checkpoint,final.local.FIT,final.departure.SOURCE,final.H_SOURCE,final.u.g.A,final.u.g.POLICY,final.u.g.FIX,
                  Path(manifest['scene']),Path(manifest['deploy']),final.BRIDGE,
                  RESEARCH/'logs/A_handoff_chain_20261015/private/bridge.cpp',
                  RESEARCH/'scripts/analysis/audit_go2_single_tread_success_states.py']
    refs={str(p):sha(p) for p in source_paths}
    plan={'checkpoint':str(checkpoint),'source_hashes':refs,'CPU_contract':contract,'cases':[2,1],
          'stack':['A','FR fit100','preserved R40','connected PPO120'],'scene':manifest['scene'],'deploy':manifest['deploy'],
          'physics_dt':.002,'control_dt':.02,'policy_horizon_s':25,'FixStand_s':3,
          'scope':'fresh selected recordings, strict first-tread recovery+departure; not success-rate evaluation',
          'timing':'row is pre-next-command state; target/torque from preceding interval; obs and action_next generate following interval',
          'drive_timing':'native cached ctrl/qfrc/sensordata after previous step; no live mj_forward',
          'no_training':True,'no_robot_connection':True}
    (OUT/'PLAN.json').write_text(json.dumps(plan,indent=2));print('PREFLIGHT',contract,flush=True)
    spec=importlib.util.spec_from_file_location('go2_native_recovery_ppo_bridge',final.BRIDGE if verify else ROOT/'data/final120-native/bridge.so')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    # Compare n=1 start with the previously audited full-start candidate arm.
    refpath=RESEARCH/'logs/stage_feature_finalist_comparison_20261016/matched11400000/TRACE.npz'
    with np.load(refpath) as z: reference=z['states'][:8,384+np.array([2,1])].copy()
    records=[]
    for index,case in enumerate((2,1)):
        b=module.Bridge(manifest['scene'],manifest['deploy'],str(final.u.g.FIX),str(final.u.g.POLICY),1,11400000+case,False)
        b.diagnostic_timing(False,False);obs=b.reset().copy();s=b.recovery_measurements().copy();mech=b.mechanical().copy()
        o=final.u.UnitObserver(1);p=final.SequenceProcess(1);p.reset(np.arange(1),s)
        rt=final.LinkedRuntime(obs,s,mech);rt.r=Runtime(obs,s,mech)
        rt.r.window=final.CurrentUnitWindow(1,np.ones(1,bool));rt.history=final.ProcessHistory(1);route=Route(actor)
        arrays={k:[] for k in ['states','mechanical','obs','base_action','H','R','extra','action_next','features','history','current','handoff']+([] if verify else ['drive','feet'])}
        start=time.monotonic();initial_error=0.
        for tick in range(1250):
            if tick<8:
                err=float(abs(s[0,final.departure.PHYSICAL]-reference[tick,index,final.departure.PHYSICAL]).max())
                initial_error=max(initial_error,err)
                assert err<1e-7,('n1 start differs from audited source',case,tick,err)
            packet=None if verify else b.dashboard_telemetry();base=b.source_actions().copy()
            f,mem,hm,rm,rd,hd=prepare(base,obs,s,mech,o,p,rt,r,fit)
            extra=route(ix=np.arange(1),obs=obs,s=s,mech=mech,o=o,p=p,f=f,mem=mem,rt=rt,r=r,fit=fit,base=base,hd=hd,rd=rd,hm=hm,rm=rm)
            rt.last[~o.rec]+=extra[~o.rec];total=hd+rd+extra
            allowed=(o.current==2)&(o.event|(abs(rd).max(1)>0))
            assert abs(total[~allowed]).max(initial=0)<1e-8
            cmd=np.clip(base+total,-4,4).astype(np.float32)
            values={'states':s,'mechanical':mech,'obs':obs,
                    'base_action':base,'H':hd,'R':rd,'extra':extra,'action_next':cmd,'features':f,'history':mem,
                    'current':o.current,'handoff':b.handoff_details()}
            if packet is not None:values.update(drive=packet['drive'],feet=packet['feet'])
            for k,v in values.items():arrays[k].append(v.copy())
            obs=b.step_course(cmd)['obs'].copy();s=b.recovery_measurements().copy();mech=b.mechanical().copy()
            p.update(s,mech[:,[50,47]].copy())
            if tick%250==0:print('ROLLOUT',case,tick,'elapsed',round(time.monotonic()-start,2),flush=True)
        arrays={k:np.asarray(v) for k,v in arrays.items()}
        e,success,ticks,flags=replay(arrays['states'],arrays['mechanical'][:,:,[50,47]])
        arrays.update({f'event_{k}':v for k,v in flags.items()})
        category='success' if success[0,0] else 'no_pair' if not e.pair[0,0] else 'pair_no_recovery' if not e.recovered[0,0] else 'recovery_no_departure'
        result={'case':case,'offset':11400000+case,'native_rng_seed':11401000+case,'category':category,
                'first_tread_success':bool(success[0,0]),'first_tread_pair':bool(e.pair[0,0]),'first_tread_recovered':bool(e.recovered[0,0]),
                'event_steps':{k:int(v[0,0]) for k,v in ticks.items()},'all_treads_success':success[0].tolist(),
                'first8_physical_max_error':initial_error,'elapsed_s':time.monotonic()-start,'rows':1250,
                'H_R_extra_nonzero_steps':[int((abs(arrays[k][:,0]).max(1)>1e-8).sum()) for k in ('H','R','extra')]}
        assert bool(success[0,0])==(case==2),('fresh outcome differs',result)
        folder=OUT/f'case{case}';folder.mkdir();np.savez_compressed(folder/'rollout.npz',**arrays)
        if verify:
            with np.load(actual_capture/f'case{case}/rollout.npz') as saved:
                parity={k:float(abs(v-saved[k]).max(initial=0)) for k,v in arrays.items() if k in saved.files and v.dtype.kind not in 'b'}
            assert all(v==0 for v in parity.values()),parity
            result['full_trajectory_telemetry_noninterference']=parity
        (folder/'RESULT.json').write_text(json.dumps(result,indent=2));records.append(result);print('RESULT',result,flush=True)
        del b
    assert all(sha(p)==h for p,h in refs.items())
    (OUT/'RESULT.json').write_text(json.dumps({'runs':records,'original_sources_unchanged':True},indent=2))
if __name__=='__main__':main()
