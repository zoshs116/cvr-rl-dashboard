"""Check all raw/input/world frames, every decoded movie and source preservation."""
from pathlib import Path
import json,subprocess,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,digest
from backend.scene_logging import aligned_height_points
from rerun.chunk import RrdReader
from backend.recordings import build_rrd
ROOT=Path(__file__).resolve().parents[1];store=Store();manifest=json.loads((ROOT/'artifacts/v9-final-recordings.json').read_text());report={'runs':[]}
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
    run=store.run(item['run_id']);root=Path(run['session_root']);raw=store.table(run['id'],'0','0').to_pydict()
    assert len(run['media'])==2 and len(run['sensor_frames'])==1000 and len(raw['_step'])==1000
    with np.load(root/'rollout.npz') as z:
        assert np.array_equal(raw['joint/FR_calf_joint/torque'],z['drive'][:,0,14])
        assert np.array_equal(raw['base/x'],z['mechanical'][:,0,0])
        error=0.;xyerror=0.;all_obs=z['obs'][:,0].copy();all_world=z['grid_world'][:,0].copy()
        for i,frame in enumerate(run['sensor_frames']):
            with np.load(frame['file']['path']) as f:
                assert np.array_equal(f['elevation_m'],all_obs[i,235:508].reshape(21,13)/5)
                world=aligned_height_points(f);assert world.shape==(273,3)
                assert np.array_equal(f['world_xyz'].reshape(273,3),all_world[i,:,:3])
                pose=f['input_pose_wxyz'];q=pose[3:]/np.linalg.norm(pose[3:]);w,x,y,zz=q
                lateral=np.array([2*(x*y-w*zz),1-2*(x*x+zz*zz)]);lateral/=np.linalg.norm(lateral);forward=np.array([lateral[1],-lateral[0]])
                xx,yy=np.meshgrid(f['x'],f['y'],indexing='ij');xy=pose[:2]+xx[:,:,None]*forward+yy[:,:,None]*lateral
                xyerror=max(xyerror,float(abs(xy-f['world_xyz'][:,:,:2]).max()))
                error=max(error,float(abs((f['world_xyz'][:,:,2]-f['reference_height_m'])*5-all_obs[i,235:508].reshape(21,13)).max()))
                assert frame['time_s']==raw['_time'][i]
        assert error<2e-6 and xyerror<2e-6,(error,xyerror)
    rrd=build_rrd(store,run['id'],'0','0','elevation','policy_height');paths={str(c.entity_path).lstrip('/') for c in RrdReader(rrd).stream().to_chunks()}
    for name in ['environment/upper_tread','environment/lower_floor','robot/base_pose','robot/joints/FR_calf_joint','sensors/policy_height/points']:assert name in paths,name
    assert digest(Path(run['robot']['source']['path']))==digest(Path('/home/hyeon/unitree_ros/robots/go2_description/urdf/go2_description.urdf'))
    videos=[]
    for media in run['media']:
        cmd=['/home/hyeon/miniconda3/envs/env_isaaclab/bin/python','-c',probe,media['file']['path']]
        proc=subprocess.run(cmd,capture_output=True,text=True,check=True);v=json.loads(proc.stdout)
        assert v['width']==1280 and v['height']==720 and v['frames']==len(media['frame_times'])
        assert v['fps']==50*media['playback_rate']
        assert v['frames']==(115 if item['slug']=='success' else 210)
        for t in media['frame_times']:assert abs(raw['_time'][int(round(t/.02))]-t)<1e-7
        assert digest(Path(media['file']['path']))==media['file']['sha256'];videos.append(v|{'label':media['label']})
    result=run['metadata']['outcome']['assessment'];assert result['sequential']==(item['slug']=='success')
    assert result['recovery_plus05s']==(item['slug']=='success')
    assert (result['events']['posture_loss'] is not None)==(item['slug']=='failure')
    report['runs'].append({'slug':item['slug'],'run_id':run['id'],'rows':1000,'height_frames':1000,'video':videos,'grid_input_max_error':error,'input_pose_to_world_XY_max_error_m':xyerror,'same_urdf_bytes':True,'same_scene_and_robot_in_sensor_rrd':True})
plan=json.loads((ROOT/'data/captures/single-drop-v9-20261028/PLAN.json').read_text());refs=plan['source_hashes'];bad=[path for path,h in refs.items() if digest(Path(path))!=h];assert not bad
parity=json.loads((ROOT/'artifacts/v9-original-bridge-parity/RESULT.json').read_text());assert all(all(v==0 for v in r['telemetry_noninterference'].values()) for r in parity['runs'])
report.update(status='passed',external_source_count=len(refs),changed_external_sources=bad,telemetry_noninterference='Both1000-step trajectories exactly match original bridge states,547obs,action,residuals,history andhandoff')
(ROOT/'artifacts/v9-capture-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps({'status':'passed','runs':2,'height_frames':2000,'decoded_videos':4,'external_sources_unchanged':len(refs)}))
