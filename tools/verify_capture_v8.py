"""Verify fresh imported samples, height frames and every decoded video frame."""
from pathlib import Path
import json,subprocess,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,digest
store=Store();root=Path(__file__).resolve().parents[1]
ids=json.loads((root/'artifacts/v8-final-policy.json').read_text());results=[]
probe=r'''import cv2,json,sys
v=cv2.VideoCapture(sys.argv[1]);w=int(v.get(cv2.CAP_PROP_FRAME_WIDTH));h=int(v.get(cv2.CAP_PROP_FRAME_HEIGHT));fps=v.get(cv2.CAP_PROP_FPS);n=0
while True:
 ok,img=v.read()
 if not ok:break
 assert img.shape[:2]==(h,w)
 n+=1
v.release();print(json.dumps(dict(width=w,height=h,fps=fps,decoded_frames=n,duration=n/fps)))
'''
for case,runid in zip((2,1),ids['run_ids']):
    run=store.run(runid);session=Path(run['session_root']);raw=store.table(runid,'0','0').to_pydict()
    with np.load(session/'rollout.npz') as z:
        assert len(raw['_step'])==1250 and len(run['sensor_frames'])==1250
        for i in [0,444,491,507,1249]:
            assert raw['joint/FR_calf_joint/torque'][i]==z['drive'][i,0,14]
            assert raw['policy_input/235'][i]==z['obs'][i,0,235]
            with np.load(run['sensor_frames'][i]['file']['path']) as f:
                assert np.array_equal(f['elevation_m'],z['obs'][i,0,235:508].reshape(21,13)/5)
            assert run['sensor_frames'][i]['time_s']==raw['_time'][i]
    assert run['metadata']['outcome']['first_tread_success']==(case==2)
    videos=[]
    for m in run['media']:
        file=m['file']['path']
        proc=subprocess.run(['/home/hyeon/miniconda3/envs/env_isaaclab/bin/python','-c',probe,file],capture_output=True,text=True,check=True)
        v=json.loads(proc.stdout);assert v['width']==1280 and v['height']==720 and v['fps']==50
        assert v['decoded_frames']==len(m['frame_times']) and len(m['frame_times']) in [301,1250]
        for t in m['frame_times']:assert abs(raw['_time'][int(round(t/.02))]-t)<1e-7
        videos.append(v|{'label':m['label'],'source_file_sha256':digest(Path(file))})
    results.append({'case':case,'run_id':runid,'rows':1250,'signals':len(run['signals']),'height_frames':len(run['sensor_frames']),
                    'exact_samples_checked':[0,444,491,507,1249],'videos':videos,'first_tread_result':run['metadata']['outcome_label']})
report={'status':'passed','method':'raw NPZ versus imported Parquet samples; OpenCV decode all four videos; exact frame count and source timestamp mapping; first-tread strict outcome','runs':results}
(root/'artifacts/v8-capture-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({'status':report['status'],'videos':sum(len(r['videos']) for r in results),'runs':len(results),'height_frames':2500}))
