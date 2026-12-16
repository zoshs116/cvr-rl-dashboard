"""Every movie frame, input point and source clock of the corrected pair."""
from pathlib import Path
import json,subprocess,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,digest
from backend.scene_logging import aligned_height_points
from backend.recordings import build_rrd
from rerun.chunk import RrdReader
ROOT=Path(__file__).resolve().parents[1];store=Store();manifest=json.loads((ROOT/'artifacts/v11-final-recordings.json').read_text());report={'runs':[]}
probe=r'''import cv2,json,sys
v=cv2.VideoCapture(sys.argv[1]);w=int(v.get(cv2.CAP_PROP_FRAME_WIDTH));h=int(v.get(cv2.CAP_PROP_FRAME_HEIGHT));fps=v.get(cv2.CAP_PROP_FPS);n=0
while True:
 ok,img=v.read()
 if not ok:break
 assert img.shape[:2]==(h,w)
 n+=1
v.release();print(json.dumps(dict(width=w,height=h,fps=fps,frames=n,duration=n/fps)))
'''
for item in manifest['runs']:
 run=store.run(item['run_id']);root=Path(run['session_root']);table=store.table(run['id'],'0','0').to_pydict();steps=table['_step'];times=table['_time'];paired=run['metadata']['paired_playback'];n=len(steps)
 assert steps==list(range(paired['start_step'],paired['end_step']+1)) and n==len(run['sensor_frames'])==paired['rows']
 assert len(run['media'])==1 and n==item['rows'];assert times[0]==paired['start_time_s'] and times[-1]==paired['end_time_s'];assert run['metadata']['default_step']==steps[0]
 with np.load(root/'rollout.npz') as z:
  assert len(z['states'])==1501
  assert np.array_equal(table['joint/FR_calf_joint/torque'],z['drive'][steps,0,14]);assert np.array_equal(table['base/x'],z['mechanical'][steps,0,0])
  assert np.allclose(times,z['states'][steps,0,40]-z['states'][0,0,40],rtol=0,atol=0)
  all_obs=z['obs'][steps,0];all_world=z['grid_world'][steps,0];error=0.;xyerror=0.
  for i,frame in enumerate(run['sensor_frames']):
   with np.load(frame['file']['path']) as f:
    assert frame['step']==steps[i] and frame['time_s']==times[i]
    assert np.array_equal(f['elevation_m'],all_obs[i,235:508].reshape(21,13)/5)
    assert np.array_equal(aligned_height_points(f),all_world[i,:,:3]);pose=f['input_pose_wxyz'];q=pose[3:]/np.linalg.norm(pose[3:]);w,x,y,zz=q
    lateral=np.array([2*(x*y-w*zz),1-2*(x*x+zz*zz)]);lateral/=np.linalg.norm(lateral);forward=np.array([lateral[1],-lateral[0]])
    xx,yy=np.meshgrid(f['x'],f['y'],indexing='ij');xy=pose[:2]+xx[:,:,None]*forward+yy[:,:,None]*lateral
    xyerror=max(xyerror,float(abs(xy-f['world_xyz'][:,:,:2]).max()));error=max(error,float(abs((f['world_xyz'][:,:,2]-f['reference_height_m'])*5-all_obs[i,235:508].reshape(21,13)).max()))
  assert error<2e-6 and xyerror<2e-6
 media=run['media'][0];assert media['source_steps']==steps and media['frame_times']==times
 proc=subprocess.run(['/home/hyeon/miniconda3/envs/env_isaaclab/bin/python','-c',probe,media['file']['path']],check=True,capture_output=True,text=True);v=json.loads(proc.stdout);assert v=={'width':1280,'height':720,'fps':50.,'frames':n,'duration':n/50}
 assert digest(Path(media['file']['path']))==media['file']['sha256']
 ev=run['metadata']['outcome']['assessment']['events'];assessment=run['metadata']['outcome']['assessment']
 if item['slug']=='success':
  assert assessment['sequential'] and assessment['stable_2s'] and assessment['max_both_unloaded_s']==0 and ev['posture_loss'] is None and ev['fall'] is None and steps[-1]>=ev['stable_2s']+50
 else:
  assert ev['first_contact']<ev['fall']<steps[-1] and steps[-1]>=ev['fall']+75 and 1 in table['fallen']
 rrd=build_rrd(store,run['id'],'0','0','elevation','policy_height');paths={str(c.entity_path).lstrip('/') for c in RrdReader(rrd).stream().to_chunks()}
 for name in ['environment/upper_tread','environment/lower_floor','robot/base_pose','robot/joints/FR_calf_joint','sensors/policy_height/points']:assert name in paths,name
 parity=json.loads((ROOT/f'artifacts/v11-original-bridge-parity/{item["slug"]}/PARITY.json').read_text());assert all(v==0 for v in parity.values())
 report['runs'].append({'slug':item['slug'],'run_id':run['id'],'rows':n,'window_steps':[steps[0],steps[-1]],'window_times_s':[times[0],times[-1]],'video':v,'grid_input_max_error':error,'world_xy_max_error':xyerror,'same_map_robot_points':True,'original_bridge_max_error':max(parity.values())})
plan=json.loads((ROOT/'data/captures/single-drop-v11-20261028/PLAN.json').read_text());bad=[path for path,h in plan['source_hashes'].items() if digest(Path(path))!=h];assert not bad
old=json.loads((ROOT/'artifacts/v11-replaced-run-documents.json').read_text());assert all(Path(r['session_root']).is_dir() for r in old)
report.update(status='passed',original_files_preserved=True,changed_external_sources=bad,source_count=len(plan['source_hashes']))
(ROOT/'artifacts/v11-capture-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False))
