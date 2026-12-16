"""Read-only natural-seed search on the exact single-drop controller.

No changes to the model, scene, commands, gains or inputs. Supplementary
modules are inactive on tread1 by their original gate; verify that online.
"""
import os,sys,json,time,importlib.util,argparse
from pathlib import Path
os.environ['PYTHONDONTWRITEBYTECODE']='1'
os.environ['GO2_RECOVERY_FULL_START']='1'
for key in list(os.environ):
 if key.startswith(('GO2_COMMAND_','GO2_RESPONSE_','GO2_GAP_')) or key in ('GO2_COURSE_PHYSICAL_PRECONTACT','GO2_NATIVE_CURRENT_PD','GO2_NATIVE_CURRENT_SENSORS'):os.environ.pop(key)
import numpy as np
import torch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,'/home/hyeon/HandStand/scripts/analysis')
import evaluate_go2_single_drop_open_floor as single
import go2_event_link as u
from capture_single_drop_v9 import assess

def main():
 p=argparse.ArgumentParser();p.add_argument('--offset',type=int,required=True);p.add_argument('--n',type=int,default=64);p.add_argument('--seconds',type=float,default=30);args=p.parse_args()
 torch.set_num_threads(1)
 out=ROOT/'data/captures/single-drop-v11-search'/f'{args.offset}-n{args.n}-{args.seconds:g}s';out.mkdir(parents=True,exist_ok=False)
 plan=json.loads((single.OUT/'PLAN.json').read_text());bridge=ROOT/'data/final120-native-v9/bridge.so';spec=importlib.util.spec_from_file_location('go2_native_recovery_ppo_bridge',bridge);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 refs={p:single.sha(Path(p)) for p in [plan['scene'],plan['deploy'],str(u.g.POLICY),str(bridge)]}
 b=mod.Bridge(plan['scene'],plan['deploy'],str(u.g.FIX),str(u.g.POLICY),args.n,args.offset,False);obs=b.reset().copy();s=b.recovery_measurements().copy();o=u.UnitObserver(args.n)
 states=[];start=time.monotonic();scope=0
 for tick in range(round(args.seconds/.02)+1):
  o.update(obs,s);assert (o.current<2).all() and not o.event.any();states.append(s.copy())
  obs=b.step_course(b.source_actions())['obs'].copy();s=b.recovery_measurements().copy()
  if tick%250==0:print('SEARCH',args.offset,tick,'fallen',int(s[:,36].sum()),'elapsed',round(time.monotonic()-start,1),flush=True)
 raw=np.array(states);np.savez_compressed(out/'TRACE.npz',states=raw)
 rows=[]
 for case in range(args.n):
  v=raw[:,case];a=assess(v,None);e=a['events'];contact=e['first_contact'];pair=e['pair'];rec=e['recovery'];fall=e['fall']
  if rec is not None:
   end=min(len(v)-1,rec+150);q=v[rec:end+1];a['followthrough']={'duration_s':float(q[-1,40]-q[0,40]),'min_gx':float(q[:,10].min()),'horizontal_rms':float(np.sqrt(np.mean(np.sum(q[:,94:96]**2,1)))),'angular_rms':float(np.sqrt(np.mean(np.sum(q[:,91:94]**2,1)))),'max_yaw_rad':float(abs(q[:,7]).max())}
  a.update(offset=args.offset,case=case,rows=len(v),actual_fall_after_contact=contact is not None and fall is not None and fall>contact)
  rows.append(a)
 (out/'RESULT.json').write_text(json.dumps({'cases':rows,'scene':plan['scene'],'deploy':plan['deploy'],'source_hashes':refs,'seconds':args.seconds,'no_training':True},indent=2))
 assert all(single.sha(Path(p))==h for p,h in refs.items())
 print('FALLS',json.dumps([r for r in rows if r['actual_fall_after_contact']]),flush=True)
 print('STABLE',json.dumps(sorted([r for r in rows if r['sequential'] and r['recovery_plus2s']],key=lambda r:r.get('followthrough',{}).get('min_gx',-2),reverse=True)[:5]),flush=True)
if __name__=='__main__':main()
