"""Actual registered values, source preservation, clock and sensor integrity."""
from pathlib import Path
import json,csv,sqlite3
import numpy as np
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import ROOT,Store,digest
from backend.semantics import enrich_run
from backend.recordings import build_rrd
from backend.robot import build_robot_rrd
from backend.sensor_quality import sensor_quality
s=Store();r=json.loads((ROOT/'artifacts/v18-registered.json').read_text());pid=r['policy_id'];p=s.policy(pid);sim=s.run(r['simulation_run_id']);report={'checks':[],'physical_robot_connected':False}
def check(label):report['checks'].append(label);print(label,flush=True)
refs=json.loads((ROOT/'artifacts/v18-before/source_hashes.json').read_text());assert all(digest(Path(path))==sha for path,sha in refs.items())
before=sqlite3.connect(ROOT/'artifacts/v18-before/catalog.sqlite3');now=sqlite3.connect(ROOT/'data/catalog.sqlite3')
for table in ['policies','runs']:
 old=before.execute('SELECT * FROM '+table).fetchall();new=now.execute('SELECT * FROM '+table).fetchall();assert all(row in new for row in old),table
check(f'Original {len(refs)} research files and all previous policy/run rows unchanged')
assert p['model_source']['sha256']==p['manifest']['learned_policy']['onnx_sha256'] and p['inputs'][0]['shape']==[1,235] and p['control_dt']==.02
assert p['config']['deployment']['external_position_hold']['mode']=='active'
check('Frozen model19098 hash, 235→12 ABI and original external controller parameters verified')
raw=s.table(sim['id'],'0','0').to_pydict()
with np.load(ROOT/'data/v54-flat-v18/flat32/rollout.npz') as z:
 for i in range(235):assert np.array_equal(raw[f'policy_input/{i:03d}'],z['obs'][:,i])
 for i in range(12):
  assert np.array_equal(raw[f'action/policy/{i:02d}'],z['action'][:,i])
  joint=sim['robot']['joints'][i]['name'];assert np.array_equal(raw['joint/'+joint+'/position'],z['mechanical'][:,13+i])
 assert np.array_equal(raw['_time'],z['time_s']) and len(raw['_time'])==1601
 m=z['mechanical'];q=m[:,[4,5,6,3]];angle=np.unwrap(np.arctan2(-2*(q[:,0]*q[:,1]-q[:,3]*q[:,2]),1-2*(q[:,0]**2+q[:,2]**2)))
 report['simulation_motion']={'forward_dx_m':float(m[650,0]-m[400,0]),'backward_dx_m':float(m[900,0]-m[650,0]),'left_yaw_change_deg':float(np.degrees(angle[1100]-angle[900])),'right_yaw_change_deg':float(np.degrees(angle[1300]-angle[1100])),'last_gravity_x':float(z['imu'][-1,0])}
 assert report['simulation_motion']['forward_dx_m']>0 and report['simulation_motion']['backward_dx_m']<0
 assert report['simulation_motion']['left_yaw_change_deg']>0 and report['simulation_motion']['right_yaw_change_deg']<0 and report['simulation_motion']['last_gravity_x']>.6
media=sim['media'][0];assert media['validation']['decoded_frames']==1601 if 'decoded_frames' in media['validation'] else len(media['frame_times'])==1601
assert media['frame_times']==raw['_time'] and raw['_time'][0]==0 and raw['_time'][-1]==32
assert len(sim['sensor_frames'])==161
for f in sim['sensor_frames']:
 points=np.load(f['file']['path']);assert np.isfinite(points).all() and abs(points[:,2]).max(initial=0)<1e-5
 assert f['time_s']==raw['_time'][raw['_step'].index(f['step'])]
check('All 235 inputs,12 actions,joints and1601 video frames share exact source times;161 raycast frames use same scene')
for rr in [v for v in r['records'] if v['type']=='historical_real_hold']:
 run=s.run(rr['id']);data=s.table(run['id'],'0','0').to_pydict();order=p['config']['deployment']['joint_ids_map'];joints=[j['name'] for j in sim['robot']['joints']]
 with Path(run['metadata']['source_original']).open() as f:rows=list(csv.DictReader(f))
 assert len(rows)==run['rows'] and not run.get('robot') and not run.get('media')
 for i,sdk in enumerate(order):
  assert np.array_equal(data[f'joint/{joints[sdk]}/position'],[float(row[f'q_art_{i}']) for row in rows])
 assert all(x['unit']=='' for x in run['signals'] if x['name'].startswith('foot_force_'))
 enriched=enrich_run(run);assert next(x for x in enriched['signals'] if x['name']=='joint/FL_hip_joint/position')['joint']==joints[3]
 assert run['metadata']['raw_signal_aliases']['q_art_0']=='joint/FL_hip_joint/position' and not any(x['name']=='q_art_0' for x in enriched['signals'])
check('Both archived physical trials preserve all samples, named joint mapping and uncalibrated foot-force semantics')
cloud_id=next(v['id'] for v in r['records'] if 'LiDAR 원본' in v['name']);cloud=s.run(cloud_id);assert len(cloud['sensor_frames'])==1161
quality=sensor_quality(s,cloud_id,kind='pointcloud',sensor_id='real_lidar',env='0',episode='0',step=500)
assert quality['temporal']['missing_frames'] is None and quality['temporal']['latency'] is None
assert not cloud.get('robot') and cloud['metadata']['policy_association']=='historical_reference_not_checkpoint_attested'
check('All1161 real LiDAR frames registered; independent bag clocks and unavailable packet-loss/latency remain explicit')
assert build_robot_rrd(s,sim['id'],'0','0').stat().st_size>1000
assert build_rrd(s,sim['id'],'0','0','pointcloud','sim_raycast','scene').stat().st_size>1000
assert build_rrd(s,cloud_id,'0','0','pointcloud','real_lidar','points').stat().st_size>1000
check('Actual URDF, simulation map+sensor RRD and real LiDAR RRD generation passed')
from backend.live import LiveManager
profile=LiveManager(s).config(r['live_source_id']);assert not profile['mapping_confirmed'] and profile['reference_run_id']==sim['id']
check('V5.4 read-only live profile saved but stopped; no hardware or ROS processes started')
report.update(status='passed',policy_id=pid,simulation_run_id=sim['id'],real_lidar_run_id=cloud_id,total_runs=len(s.runs(pid)))
(ROOT/'artifacts/v18-data-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False),flush=True)
