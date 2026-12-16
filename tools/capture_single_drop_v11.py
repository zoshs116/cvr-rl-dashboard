"""Capture a natural selected seed using the complete frozen final runtime."""
from pathlib import Path
import os,sys,json,importlib.util,time,argparse
os.environ['PYTHONDONTWRITEBYTECODE']='1';os.environ['GO2_RECOVERY_FULL_START']='1'
for key in list(os.environ):
 if key.startswith(('GO2_COMMAND_','GO2_RESPONSE_','GO2_GAP_')) or key in ('GO2_COURSE_PHYSICAL_PRECONTACT','GO2_NATIVE_CURRENT_PD','GO2_NATIVE_CURRENT_SENSORS'):os.environ.pop(key)
import numpy as np
import torch
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/captures/single-drop-v11-20261028'
sys.path.insert(0,'/home/hyeon/HandStand/scripts/analysis')
import evaluate_go2_finalist_five_arrival as final
import evaluate_go2_single_drop_open_floor as single
from capture_single_drop_v9 import assess

def stable_window(s,first):
 if first is None:return None
 for end in range(first+100,min(len(s),first+300)):
  q=s[end-100:end+1];loaded=(q[:,32:34]>.515)&(abs(q[:,34:36]+.048)<.025)&(q[:,41:43]>=.1*q[:,39,None])
  if (q[:,10]>.8).all() and (q[:,11]<.5).all() and loaded.any(1).mean()>=.95 and np.sqrt(np.mean(np.sum(q[:,94:96]**2,1)))<=.25 and np.sqrt(np.mean(np.sum(q[:,91:94]**2,1)))<=1.2 and np.sqrt(np.mean(q[:,93]**2))<=.8:return end
 return None

def main():
 p=argparse.ArgumentParser();p.add_argument('--slug',required=True);p.add_argument('--offset',type=int,required=True);p.add_argument('--case',type=int,required=True);p.add_argument('--seconds',type=float,default=30);p.add_argument('--verify-original',action='store_true');args=p.parse_args()
 folder=(ROOT/'artifacts/v11-original-bridge-parity' if args.verify_original else OUT)/args.slug;folder.mkdir(parents=True,exist_ok=False);torch.set_num_threads(1);torch.backends.cuda.matmul.allow_tf32=False
 actor,fit,r=final.load_actors();prepare=final.cpu_copy(final.local.prepare);Runtime=final.cpu_copy(final.whole.ActualSecondRuntime);Route=final.cpu_copy(final.pilots.ActorRoute)
 plan=json.loads((ROOT/'data/captures/single-drop-v9-20261028/PLAN.json').read_text());refs=plan['source_hashes'];assert all(final.sha(Path(p))==h for p,h in refs.items())
 if not args.verify_original and not (OUT/'PLAN.json').exists():(OUT/'PLAN.json').write_text(json.dumps({**plan,'selection':'V11 natural seeds; full frozen runtime; paired source windows; no policy or condition changes','previous_plan':str(ROOT/'data/captures/single-drop-v9-20261028/PLAN.json')},indent=2))
 spec=importlib.util.spec_from_file_location('go2_native_recovery_ppo_bridge',final.BRIDGE if args.verify_original else plan['bridge']);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 b=module.Bridge(plan['scene'],plan['deploy'],str(final.u.g.FIX),str(final.u.g.POLICY),1,args.offset+args.case,False);b.diagnostic_timing(False,False)
 obs=b.reset().copy();s=b.recovery_measurements().copy();m=b.mechanical().copy();o=final.u.UnitObserver(1);p=final.SequenceProcess(1);p.reset(np.arange(1),s);rt=final.LinkedRuntime(obs,s,m);rt.r=Runtime(obs,s,m);rt.r.window=final.CurrentUnitWindow(1,np.ones(1,bool));rt.history=final.ProcessHistory(1);route=Route(actor)
 names=['states','mechanical','obs','base_action','H','R','extra','action_next','features','history','current','handoff']+([] if args.verify_original else ['drive','feet','input_pose','grid_world','grid_reference']);data={k:[] for k in names}
 start=time.monotonic()
 for tick in range(round(args.seconds/.02)+1):
  packet={} if args.verify_original else b.dashboard_telemetry();base=b.source_actions().copy();f,mem,hm,rm,rd,hd=prepare(base,obs,s,m,o,p,rt,r,fit)
  ex=route(ix=np.arange(1),obs=obs,s=s,mech=m,o=o,p=p,f=f,mem=mem,rt=rt,r=r,fit=fit,base=base,hd=hd,rd=rd,hm=hm,rm=rm)
  rt.last[~o.rec]+=ex[~o.rec];cmd=np.clip(base+hd+rd+ex,-4,4).astype(np.float32)
  assert (o.current<2).all() and not np.any(hd) and not np.any(rd) and not np.any(ex)
  values={'states':s,'mechanical':m,'obs':obs,'base_action':base,'H':hd,'R':rd,'extra':ex,'action_next':cmd,'features':f,'history':mem,'current':o.current,'handoff':b.handoff_details(),**packet}
  for k in names:data[k].append(values[k].copy())
  obs=b.step_course(cmd)['obs'].copy();s=b.recovery_measurements().copy();m=b.mechanical().copy();p.update(s,m[:,[50,47]].copy())
  if tick%500==0:print('CAPTURE',args.slug,tick,round(time.monotonic()-start,2),flush=True)
 data={k:np.asarray(v) for k,v in data.items()};s=data['states'][:,0];status=assess(s,None);ev=status['events'];stable=stable_window(s,ev['pair']);ev['stable_2s']=stable
 status['stable_2s']=stable is not None
 if stable is not None:
  q=s[stable-100:stable+1];status['stable_window']={'duration_s':float(q[-1,40]-q[0,40]),'min_gx':float(q[:,10].min()),'horizontal_rms_mps':float(np.sqrt(np.mean(np.sum(q[:,94:96]**2,1)))),'angular_rms_radps':float(np.sqrt(np.mean(np.sum(q[:,91:94]**2,1))))}
 if args.verify_original:
  with np.load(OUT/args.slug/'rollout.npz') as saved:parity={k:float(abs(v-saved[k]).max(initial=0)) for k,v in data.items()}
  assert all(v==0 for v in parity.values()),parity
  (folder/'PARITY.json').write_text(json.dumps(parity,indent=2));print('ORIGINAL_BRIDGE_PARITY',json.dumps(parity),flush=True)
 else:assert np.array_equal(data['grid_world'][:,:,:,3],data['obs'][:,:,235:508])
 np.savez_compressed(folder/'rollout.npz',**data)
 result={**status,'slug':args.slug,'offset':args.offset,'case':args.case,'native_rng_seed':1000+args.offset+args.case,'rows':len(s),'source_files_preserved':True}
 if ev['first_contact'] is not None:
  first=max(0,ev['first_contact']-75)
  last=min(len(s)-1,(stable+50 if args.slug=='success' and stable is not None else ev['fall']+75 if ev['fall'] is not None else len(s)-1))
  result['window_steps']=[first,last];result['window_times_s']=[float(s[first,40]-s[0,40]),float(s[last,40]-s[0,40])]
 (folder/'RESULT.json').write_text(json.dumps(result,indent=2));assert all(final.sha(Path(p))==h for p,h in refs.items());print('RESULT',json.dumps(result),flush=True)
if __name__=='__main__':main()
