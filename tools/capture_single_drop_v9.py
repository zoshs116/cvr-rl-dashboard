"""Fresh exact final-policy single 7cm drop, with aligned observation geometry."""
from pathlib import Path
import os,sys,json,importlib.util,time
import numpy as np
import torch
os.environ['PYTHONDONTWRITEBYTECODE']='1';os.environ['GO2_RECOVERY_FULL_START']='1'
for key in list(os.environ):
    if key.startswith(('GO2_COMMAND_','GO2_RESPONSE_','GO2_GAP_')) or key in ('GO2_COURSE_PHYSICAL_PRECONTACT','GO2_NATIVE_CURRENT_PD','GO2_NATIVE_CURRENT_SENSORS'):os.environ.pop(key)
ROOT=Path(__file__).resolve().parents[1];RESEARCH=Path('/home/hyeon/HandStand')
sys.path.insert(0,str(RESEARCH/'scripts/analysis'))
import evaluate_go2_finalist_five_arrival as final
import evaluate_go2_single_drop_open_floor as single
import review_go2_single_drop_open_floor as review
from analyze_go2_9cm_stepwise import first_hold

OUT=ROOT/'data/captures/single-drop-v9-20261028'
CASES=[('success',11400000,44),('failure',11300000,13)]

def assess(s,m):
    e=single.basic_events(s);rec=review.new_recovery(s,e);t=s[:,40]
    contacts=e['contact'];lead=None if not any(j is not None for j in contacts) else min([j for j in range(2) if contacts[j] is not None],key=lambda j:contacts[j]);follow=None if lead is None else 1-lead
    upper=(s[:,32:34]<.485)&(abs(s[:,34:36]-.022)<.025)&(s[:,41:43]>=.1*s[:,39,None])
    lower=(s[:,32:34]>.515)&(abs(s[:,34:36]+.048)<.025)&(s[:,41:43]>=.1*s[:,39,None])
    support=None if lead is None else single.first_dwell(lower[:,lead]&upper[:,follow],t,.04)
    lift=None
    if lead is not None and contacts[follow] is not None:
        mask=(s[:,41+follow]<5)&(s[:,34+follow]>-.048+.007)&lower[:,lead]
        mask&=(t>=t[contacts[lead]])&(t<=t[contacts[follow]])
        lift=single.first_dwell(mask,t,.04)
    end=(contacts[follow] if lead is not None and contacts[follow] is not None else e['loss'] if e['loss'] is not None else len(s)-1)
    take=0
    if lead is not None:
        before=np.flatnonzero(upper[:contacts[lead],lead]);take=int(before[-1]) if len(before) else max(0,contacts[lead]-10)
    gap=(s[take:end+1,41:43]<5).all(1);longest=0.;age=0.
    for j in range(1,len(gap)):
        age=age+t[take+j]-t[take+j-1] if gap[j] else 0.;longest=max(longest,age)
    sequential=lead is not None and contacts[follow] is not None and support is not None and lift is not None and t[contacts[follow]]-t[contacts[lead]]>=.04-1e-7
    status={'leader':None if lead is None else ('FL','FR')[lead], 'events':{k:(None if v is None else int(v)) for k,v in {'first_contact':e['raw'],'first_lower':None if lead is None else contacts[lead],'opposite_lower':None if lead is None else contacts[follow],'upper_lower_support':support,'opposite_lift':lift,'pair':e['pair'],'recovery':rec,'posture_loss':e['loss'],'fall':e['fall']}.items()},
            'sequential':bool(sequential),'max_both_unloaded_s':float(longest),'recovery_plus05s':review.uninterrupted(s,e,rec,.5),'recovery_plus2s':review.uninterrupted(s,e,rec,2.),
            'criterion':'actual40ms lower support; actual support on both levels and following foot lift40ms; original full400ms recovery diagnostic and retained0.5s; no zero-impact or complete-stop claim'}
    if rec is not None:
        v=s[rec-20:rec+1];status['recovery_window']={'duration_s':float(v[-1,40]-v[0,40]),'horizontal_RMS_mps':float(np.sqrt(np.mean(np.sum(v[:,94:96]**2,1)))),'angular_RMS_radps':float(np.sqrt(np.mean(np.sum(v[:,91:94]**2,1)))),'yaw_rate_RMS_radps':float(np.sqrt(np.mean(v[:,93]**2)))}
    return status

def main():
    verify='--verify-original' in sys.argv;destination=ROOT/'artifacts/v9-original-bridge-parity' if verify else OUT;destination.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(1);torch.backends.cuda.matmul.allow_tf32=False
    actor,fit,r=final.load_actors();cpu=final.cpu_contract(actor);prepare=final.cpu_copy(final.local.prepare);Runtime=final.cpu_copy(final.whole.ActualSecondRuntime);Route=final.cpu_copy(final.pilots.ActorRoute)
    source_plan=json.loads((single.OUT/'PLAN.json').read_text());scene=Path(source_plan['scene']);deploy=Path(source_plan['deploy'])
    assert final.sha(scene)==source_plan['scene_sha'] and final.sha(deploy)==source_plan['deploy_sha']
    previous=json.loads((ROOT/'data/captures/final120-20261028/PLAN.json').read_text());refs={**previous['source_hashes'],str(scene):final.sha(scene),str(deploy):final.sha(deploy),str(Path(single.__file__)):final.sha(Path(single.__file__)),str(Path(review.__file__)):final.sha(Path(review.__file__))}
    bridge=final.BRIDGE if verify else ROOT/'data/final120-native-v9/bridge.so'
    plan={'scene':str(scene),'deploy':str(deploy),'checkpoint':str(final.CHECKPOINT),'source_hashes':refs,'bridge':str(bridge),'CPU_contract':cpu,
          'cases':[{'slug':slug,'offset':offset,'case':case,'seed_offset':offset+case} for slug,offset,case in CASES],
          'physics_dt':.002,'control_dt':.02,'FixStand_s':3,'map':'one actual7cm drop then unbounded lower floor',
          'timing':'row is state before next command; obs and action_next are for next interval; target/torque describe preceding interval',
          'grid_timing':'exact cached articulation pose used by original547 observation; grid_world stores actual world xyz plus processed policy input, grid_reference is original max height',
          'no_training':True,'no_robot_connection':True}
    (destination/'PLAN.json').write_text(json.dumps(plan,indent=2))
    spec=importlib.util.spec_from_file_location('go2_native_recovery_ppo_bridge',bridge);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    records=[]
    for slug,offset,case in CASES:
        b=module.Bridge(str(scene),str(deploy),str(final.u.g.FIX),str(final.u.g.POLICY),1,offset+case,False);b.diagnostic_timing(False,False)
        obs=b.reset().copy();s=b.recovery_measurements().copy();m=b.mechanical().copy()
        o=final.u.UnitObserver(1);p=final.SequenceProcess(1);p.reset(np.arange(1),s);rt=final.LinkedRuntime(obs,s,m);rt.r=Runtime(obs,s,m);rt.r.window=final.CurrentUnitWindow(1,np.ones(1,bool));rt.history=final.ProcessHistory(1);route=Route(actor)
        with np.load(single.OUT/f'connected_PPO120_first_tread_{offset}_n64/TRACE.npz') as z:reference=z['states'][:8,case].copy()
        names=['states','mechanical','obs','base_action','H','R','extra','action_next','features','history','current','handoff']+([] if verify else ['drive','feet','input_pose','grid_world','grid_reference'])
        data={k:[] for k in names};start=time.monotonic();maxerr=0.
        for tick in range(1000):
            if tick<8:
                err=float(abs(s[0,final.departure.PHYSICAL]-reference[tick,final.departure.PHYSICAL]).max());maxerr=max(maxerr,err);assert err<1e-7,(case,tick,err)
            packet={} if verify else b.dashboard_telemetry();base=b.source_actions().copy();f,mem,hm,rm,rd,hd=prepare(base,obs,s,m,o,p,rt,r,fit)
            ex=route(ix=np.arange(1),obs=obs,s=s,mech=m,o=o,p=p,f=f,mem=mem,rt=rt,r=r,fit=fit,base=base,hd=hd,rd=rd,hm=hm,rm=rm)
            rt.last[~o.rec]+=ex[~o.rec];cmd=np.clip(base+hd+rd+ex,-4,4).astype(np.float32)
            assert (o.current<2).all() and not np.any(hd) and not np.any(rd) and not np.any(ex)
            values={'states':s,'mechanical':m,'obs':obs,'base_action':base,'H':hd,'R':rd,'extra':ex,'action_next':cmd,'features':f,'history':mem,'current':o.current,'handoff':b.handoff_details(),**packet}
            for k in names:data[k].append(values[k].copy())
            obs=b.step_course(cmd)['obs'].copy();s=b.recovery_measurements().copy();m=b.mechanical().copy();p.update(s,m[:,[50,47]].copy())
            if tick%250==0:print('CAPTURE',slug,tick,'seconds',round(time.monotonic()-start,2),flush=True)
        data={k:np.asarray(v) for k,v in data.items()};status=assess(data['states'][:,0],data['mechanical'][:,0])
        if slug=='success':assert status['sequential'] and status['recovery_plus05s'] and status['max_both_unloaded_s']<1e-7 and status['events']['posture_loss'] is None
        else:assert status['events']['pair'] is None and status['events']['recovery'] is None and status['events']['posture_loss'] is not None
        result={'slug':slug,'case':case,'offset':offset,'native_rng_seed':1000+offset+case,'rows':1000,'first8_original_physical_max_error':maxerr,**status}
        if verify:
            with np.load(OUT/slug/'rollout.npz') as saved:parity={k:float(abs(v-saved[k]).max(initial=0)) for k,v in data.items()}
            assert all(v==0 for v in parity.values());result['telemetry_noninterference']=parity
        else:
            assert np.allclose(data['grid_world'][:,:,:,3],data['obs'][:,:,235:508],atol=0,rtol=0)
            z=data['grid_world'][:,:,:,2];normalized=np.maximum(-.2,np.minimum(0,z-data['grid_reference'][:,:,None]))*5
            assert abs(normalized-data['obs'][:,:,235:508]).max()<2e-6
        folder=destination/slug;folder.mkdir();np.savez_compressed(folder/'rollout.npz',**data);(folder/'RESULT.json').write_text(json.dumps(result,indent=2));records.append(result);print('VERIFIED',result,flush=True);del b
    assert all(final.sha(Path(path))==h for path,h in refs.items())
    (destination/'RESULT.json').write_text(json.dumps({'runs':records,'original_sources_preserved':True},indent=2))
if __name__=='__main__':main()
