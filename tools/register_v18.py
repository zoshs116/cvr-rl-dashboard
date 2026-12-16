"""Register V5.4 without altering any prior policy, run or research file."""
from pathlib import Path
import csv,json,shutil,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import ROOT,DATA,Store,digest,read_config
from backend.importer import import_bundle,import_csv,import_tensorboard
from backend.sessions import import_session,save_annotation
from backend.semantics import joint_label
from backend.figures import create_figure,list_figures
from backend.live import LiveManager
S=Store();OUT=DATA/'v54-flat-v18';BUNDLE=DATA/'policies/go2-v54-pointlio-19098';RESEARCH=Path('/home/hyeon/HandStand')
POLICY=import_bundle(S,BUNDLE,'Go2 · V5.4 / Point-LIO 위치 유지',training=False);pid=POLICY['id']
manifest=read_config(BUNDLE/'MANIFEST.yaml');POLICY.update(control_dt=.02,training_note='V5.4는 새 학습이 아니라 V5.3/model19098에 외부 Point-LIO와 전후 위치 보정을 붙인 시스템 버전입니다. 아래 학습 기록은 원래 V5.3 continuation입니다.',system_overview={'title':'V5.4 · 학습 정책과 외부 위치 보정','note':'235입력 정책은 LiDAR/높이맵을 직접 보지 않습니다. Point-LIO는 정책 밖에서 위치 보정 명령을 만듭니다.','items':[{'title':'① 기존 물구나무 정책','description':'model19098 · 47개 입력 × 5시점 → 속도 추정·행동 신경망 → 12관절 목표. 가중치 변경 없음.'},{'title':'② Point-LIO 위치 추정','description':'실물 LiDAR + IMU → 위치 추정. 제자리일 때 전후 위치 오차로 작은 속도 명령을 보정합니다. 수동 명령이면 보정을 해제하고 정지 후 기준점을 다시 잡습니다.'},{'title':'③ 연결한 자료의 범위','description':'새 MuJoCo 영상·동일 실행 신호/시뮬 점군, 당시 실물 위치 보정2회, 별도 LiDAR·IMU·위치 추정 bag을 구분해 봅니다. 시뮬 보정에는 정답 위치를 사용했으며 실물 Point-LIO 결과가 아닙니다.'}]})
POLICY['provenance']['v54_release']={'source_manifest':str(RESEARCH/'artifacts/go2_handstand_v5_4_pointlio_hold_model19098_2026-09-12/MANIFEST.yaml'),'manifest_sha256':digest(RESEARCH/'artifacts/go2_handstand_v5_4_pointlio_hold_model19098_2026-09-12/MANIFEST.yaml'),'no_new_training':True,'checkpoint_sha256':manifest['learned_policy']['checkpoint_sha256']}
S.save_policy(POLICY)
JOINTS=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]
MAP=POLICY['config']['deployment']['joint_ids_map'];ART=[JOINTS[i] for i in MAP]
sessions=DATA/'sessions';simroot=sessions/'v54-flat-v18-sim';simroot.mkdir(parents=True,exist_ok=True);source=OUT/'flat32';video=json.loads((source/'VIDEO.json').read_text());result=json.loads((source/'RESULT.json').read_text())
with np.load(source/'rollout.npz') as z:raw={k:z[k].copy() for k in z.files}
n=len(raw['time_s']);m=raw['mechanical'];specs={};columns={}
def add(name,values,label,unit='',category='기타',description='',provenance='recorded_sim_state',**extra):
 columns[name]=values;specs[name]={'display_name':label,'unit':unit,'category':category,'description':description,'provenance':provenance,**extra}
add('time_s',raw['time_s'],'정책 실행 시각','s','시간')
for i,a in enumerate('xyz'):
 add('base/'+a,m[:,i],'몸체 위치 '+a.upper(),'m','몸 상태',frame_id='world')
 add('base/v'+a,m[:,7+i],'세계 기준 몸체 속도 '+a.upper(),'m/s','몸 상태',frame_id='world')
 add('base/w'+a,raw['imu'][:,3+i],'IMU 각속도 '+a.upper(),'rad/s','몸 상태',frame_id='body')
 add('gravity/'+a,raw['imu'][:,i],'몸체 중력 방향 '+a.upper(),'','몸 상태',frame_id='body')
 add('imu/a'+a,raw['imu'][:,6+i],'IMU 가속도 '+a.upper(),'m/s²','센서',frame_id='imu')
 add('command/'+a,raw['command'][:,i],['전후 이동 요청','좌우 이동 요청','회전 요청'][i],['m/s','m/s','rad/s'][i],'명령','정책 밖의 수동 요청. 진입/방향/명령 전환 보정 후 정책 입력과는 다릅니다.')
for i,a in enumerate('xyzw'):add('base/q'+a,m[:,[4,5,6,3][i]],'몸체 quaternion '+a,'','몸 상태',frame_id='world')
for i,j in enumerate(JOINTS):
 for q,v,unit,label in [('position',m[:,13+i],'rad','기록 각도'),('velocity',m[:,25+i],'rad/s','기록 속도'),('target',m[:,52+i],'rad','다음 구간 적용 목표'),('error',m[:,52+i]-m[:,13+i],'rad','새 목표 − 기록 각도'),('torque',raw['drive'][:,12+i],'N·m','직전 구간 엔진 토크')]:add('joint/'+j+'/'+q,v,joint_label(j)+' · '+label,unit,'관절','상태→새 명령 계산→다음20ms 적분. 토크는 직전 구간 원본 엔진값입니다.','derived' if q=='error' else 'recorded_sim_state',joint=j,quantity=q)
 for quantity,index,label in [('requested_torque',i,'직전 요청 토크'),('sensor_torque',24+i,'시뮬 토크 센서')]:add('drive/'+j+'/'+quantity,raw['drive'][:,index],joint_label(j)+' · '+label,'N·m','구동',joint=j,quantity=quantity)
for i,leg in enumerate(['FR','FL','RR','RL']):
 add('contact/'+leg,m[:,37+i],joint_label(leg+'_foot')+' 접촉력','N','접촉','시뮬 발의 normal force 합')
 for k,a in enumerate('xyz'):
  add(f'foot/{leg}/position_{a}',raw['feet'][:,i*6+k],joint_label(leg+'_foot')+' 위치 '+a,'m','접촉',frame_id='world')
  add(f'foot/{leg}/velocity_{a}',raw['feet'][:,i*6+3+k],joint_label(leg+'_foot')+' 속도 '+a,'m/s','접촉',frame_id='world')
for i in range(235):add(f'policy_input/{i:03d}',raw['obs'][:,i],f'실제235 입력 [{i}]','','관측 입력','배율·5시점 이력 후 실제 ONNX에 전달한 원본 값')
for i in range(12):add(f'action/policy/{i:02d}',raw['action'][:,i],f'정책 출력 [{i}] · {joint_label(JOINTS[i])}','','정책 출력','원본 actor 출력, target clipping/scale 전 값')
hold_keys=['source_valid','anchor_ready','correction_engaged','source_age_s','forward_error_m','proposed_command_x','applied_command_x'];hold_labels=['위치 출처 유효','기준점 설정','위치 보정 작동','위치 표본 나이','전후 위치 오차','제안 보정 속도','적용 보정 속도']
for i,(key,label) in enumerate(zip(hold_keys,hold_labels)):add('position_hold/'+key,raw['hold'][:,i],label,'s' if key=='source_age_s' else 'm' if key=='forward_error_m' else 'm/s' if key.endswith('command_x') else 'bool','위치 보정','이 새 시뮬은 Point-LIO 대신 시뮬 정답 위치를 원래 보정기에 제공합니다.')
def write_trace(root,columns,steps=None):
 with (root/'trace.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['env_id','episode_id','step',*columns]);w.writerows([0,0,int(step),*[float(v[i]) if np.isfinite(v[i]) else '' for v in columns.values()]] for i,step in enumerate(range(len(next(iter(columns.values())))) if steps is None else steps))
write_trace(simroot,columns)
shutil.copy2(source/video['path'],simroot/video['path']);shutil.copy2(source/'rollout.npz',simroot/'rollout.npz');shutil.copytree(OUT/'scene',simroot/'scene',dirs_exist_ok=True)
robotroot=simroot/'robot';robotroot.mkdir(exist_ok=True);shutil.copy2('/home/hyeon/unitree_ros/robots/go2_description/urdf/go2_description.urdf',robotroot/'go2.urdf');shutil.copytree('/home/hyeon/unitree_ros/robots/go2_description/dae',robotroot/'dae',dirs_exist_ok=True)
np.savez_compressed(simroot/'state.npz',steps=np.arange(n),times=raw['time_s'],root_wxyz=m[:,:7],positions=m[:,13:25],joint_names=np.array(JOINTS))
events=[{'env':'0','episode':'0','step':step,'label':label,'origin':'recorded_command_schedule'} for step,label in [(0,'기립 시작'),(200,'제자리 유지'),(400,'전진 요청'),(650,'후진 요청'),(900,'좌회전 요청'),(1100,'우회전 요청'),(1300,'정지·기준점 재설정')]]
doc={'schema_version':1,'policy_id':pid,'model_sha256':POLICY['model_source']['sha256'],'trace':'trace.csv','signal_specs':specs,'metadata':{'name':'시뮬 · 기립·전후진·좌우 회전 · 32초','context':'새 MuJoCo 실행 · 위치 보정은 시뮬 정답 위치 · 실제 Point-LIO 결과 아님','paired_playback':True,'default_step':200,'conditions':{'terrain':'평지','physics_dt':.002,'control_dt':.02,'friction':.4},'time_alignment':'recorded_step','state_timing':'state before new command; target/action for following20ms; torque from preceding20ms','full_actor_input':235,'missing':['실물 Point-LIO 추정','실물 RGB 카메라','Isaac Sim 영상','실행 보상 기여도'],'position_source':'simulation_ground_truth_not_PointLIO','sensor_note':'같은 시뮬 장면의 표시용 raycast입니다. 실제 LiDAR와 정책 입력이 아닙니다.','sensor_world_overlay':{'verified':True,'basis':'same simulation world and exact recorded qpos; separate display-only raycast'}},'robot':{'urdf':'robot/go2.urdf','packages':{'go2_description':'.'},'label':'Go2 · 새 평지 시뮬 기록','joints':[{'name':j,**{q:f'joint/{j}/{q}' for q in ['position','velocity','target','error','torque']}} for j in JOINTS],'base_pose':{'position':['base/x','base/y','base/z'],'quaternion_xyzw':['base/qx','base/qy','base/qz','base/qw']},'scene_boxes':[{'name':'flat_floor','center':[0,0,-.025],'half_size':[4,4,.025]}]},'media':[video],'events':events,'replay':{'state':'state.npz','scene':'scene/scene.xml','env':'0','episode':'0'}}
(simroot/'session.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2));sim=import_session(S,simroot);sim['media']=[entry for entry in sim['media'] if entry['path']==video['path']]
frames=[];shutil.copytree(source/'raycast',simroot/'raycast',dirs_exist_ok=True)
for step in result['sensor_steps']:frames.append({'id':'sim_raycast','kind':'pointcloud','role':'simulation_sensor','file':S.register_file(pid,simroot/'raycast'/f'{step:05d}.npy'),'step':step,'time_s':step*.02,'clock_id':'mujoco_simulation','sequence':step//10,'env':'0','episode':'0','unit':'m','frame_id':'world','tolerance_steps':5})
sim['sensor_frames']=frames;sim['metadata']['artifacts']=[{'label':'전체235입력·행동·상태·토크 NPZ','file_id':S.register_file(pid,simroot/'rollout.npz')['id']}];S.save_run(sim)
for step,label in [(400,'전진 시작'),(650,'후진 시작'),(900,'좌회전 시작'),(1100,'우회전 시작'),(1300,'정지·재고정')]:
 if not any(a['label']==label for a in __import__('backend.sessions',fromlist=['annotations']).annotations(S,sim['id'],'0','0')):save_annotation(S,sim['id'],{'env':'0','episode':'0','step':step,'label':label,'focus':{'joint':'FR_calf_joint','fields':['joint/FR_calf_joint/position','joint/FR_calf_joint/target','joint/FR_calf_joint/torque']}})
records=[{'id':sim['id'],'name':sim['name'],'rows':sim['rows'],'type':'fresh_simulation'}]
physical=[]
for index,path in enumerate(manifest['physical_evidence']['unlimited_active_traces'],1):
 root=sessions/f'v54-flat-v18-real{index}';root.mkdir(exist_ok=True);original=RESEARCH/path;shutil.copy2(original,root/'original.csv')
 with original.open() as f:rows=list(csv.DictReader(f))
 cols={name:np.array([float(r[name]) for r in rows]) for name in rows[0] if name!='episode_step'};rspec={}
 def named(name,v,label,unit='',category='실측',description='',**extra):cols[name]=v;rspec[name]={'display_name':label,'unit':unit,'category':category,'description':description,'provenance':'real_recording',**extra}
 named('time_s',cols['elapsed_s'],'실행 시각','s','시간')
 for art,j in enumerate(ART):
  for q,prefix,unit,label in [('position','q_art_','rad','実測角度'),('velocity','dq_art_','rad/s','実測速度'),('torque','tau_est_art_','N·m','推定トルク'),('target','target_art_','rad','適用目標')]:named(f'joint/{j}/{q}',cols[prefix+str(art)],joint_label(j)+' · '+{'実測角度':'실측 각도','実測速度':'실측 속도','推定トルク':'추정 토크','適用目標':'적용 목표'}[label],unit,'관절','원래 실물 diagnostic에서 articulation→SDK 관절 매핑을 검증했습니다.',joint=j,quantity=q)
  named(f'joint/{j}/error',cols['target_art_'+str(art)]-cols['q_art_'+str(art)],joint_label(j)+' · 목표 − 실측','rad','관절','같은 로그 행의 목표−실측 파생값',joint=j,quantity='error')
 for i,a in enumerate('xyz'):
  named('base/w'+a,cols['w'+a],'실물 IMU 각속도 '+a,'rad/s','몸 상태',frame_id='body')
  named('imu/a'+a,cols['a'+a],'실물 IMU 가속도 '+a,'m/s²','센서',frame_id='body')
 for key,label in zip(hold_keys,hold_labels):named('position_hold/'+key,cols['position_hold_'+key],label,'s' if key=='source_age_s' else 'm' if key=='forward_error_m' else 'm/s' if key.endswith('command_x') else 'bool','위치 보정','당시 실제 Point-LIO를 이용한 보정 로그입니다.')
 for name in list(cols):
  if name.startswith('foot_force_'):named(name,cols[name],'발 힘 원본 채널 '+name[-1],'','접촉','실물 SDK 원본 값. 보정된 N 값으로 가정하지 않습니다.')
 write_trace(root,cols,np.array([int(r['episode_step']) for r in rows]));run=import_csv(S,pid,root/'trace.csv',{'name':f'실기 · Point-LIO 위치 유지 · {index}회차 / {len(rows)*.02:.1f}초','context':'당시 실물 신호 · 영상/몸체 quaternion·XYZ 없음 · LiDAR bag은 별도 시험','state_timing':'original same-row controller diagnostic; target/action order preserved','source_original':str(original),'source_original_sha256':digest(original),'missing':['동기화된 실물 영상','몸체 quaternion·XYZ','이 시험과 동기화된 LiDAR 원본','학습 보상'],'default_step':int(rows[min(200,len(rows)-1)]['episode_step'])})
 run['signals']=[s|rspec.get(s['name'],{}) for s in run['signals']];S.save_run(run);physical.append(run);records.append({'id':run['id'],'name':run['name'],'rows':run['rows'],'type':'historical_real_hold'})
# Independent sensor trial, preserving each stream's actual timestamps and sample rates.
bag=OUT/'rosbag';ex=json.loads((bag/'EXTRACT.json').read_text());bagRuns={}
labels={'lidar':'실기 · LiDAR 원본 점군 · 별도 89초 기록','handstand_pointlio_odom':'실기 · Point-LIO 위치 추정 · 별도 89초 기록','utlidar_imu':'실기 · LiDAR IMU · 별도 89초 기록','utlidar_robot_odom':'실기 · 내장 위치 추정 · 별도 89초 기록','wirelesscontroller':'실기 · 조작기 명령 · 별도 89초 기록'}
for slug,label in labels.items():
 run=import_csv(S,pid,bag/(slug+'.csv'),{'name':label,'context':'같은 ROS bag의 원본 토픽입니다. 위치 유지2회/새 시뮬과 다른 시험이며 현재 실행 가중치의 hash를 bag에서 확인하지 못했습니다.','source_bag':ex['source'],'source_bag_sha256':ex['sha256'],'policy_association':'historical_reference_not_checkpoint_attested','time_alignment':'same_rosbag_receipt_clock','source_clock_note':ex['clock'],'source_frames':ex['cloud_frames_by_index'].get('/'+slug.replace('_','/')),'missing':['정책 입력·출력','관절 상태','RGB 카메라'],'default_step':min(100,run['rows']-1)})
 signal_specs=[]
 for signal in run['signals']:
  name=signal['name'];unit='s' if name in ['time_s','sensor/header_time'] else 'm' if name.startswith('odom/position_') else 'm/s' if name.startswith('odom/body_v') else 'rad/s' if name.startswith(('odom/body_w','imu/w')) else 'm/s²' if name.startswith('imu/a') else '개' if name in ['sensor/point_count','sensor/nonfinite_removed'] else ''
  title={'sensor/header_time':'원본 센서 헤더 시각','sensor/point_count':'유효 측정점 수','sensor/nonfinite_removed':'비유한 측정점 수'}.get(name,name.replace('odom/position_','추정 위치 ').replace('odom/body_v','몸체 기준 추정 속도 ').replace('odom/body_w','몸체 기준 추정 각속도 ').replace('imu/w','LiDAR IMU 각속도 ').replace('imu/a','LiDAR IMU 가속도 '))
  signal_specs.append(signal|{'unit':unit,'display_name':title,'provenance':'real_sensor_recording','category':'센서' if slug=='lidar' or slug=='utlidar_imu' else '위치 추정','description':'ROS bag에서 역직렬화한 원본 값. 시각은 bag 수신 경과 시간이며 header 원본은 별도 보존했습니다.'})
 run['signals']=signal_specs
 if slug=='lidar':
  run['sensor_frames']=[{'id':'real_lidar','kind':'pointcloud','role':'reference','file':S.register_file(pid,bag/'clouds'/f'{i:05d}.npy'),'step':i,'env':'0','episode':'0','frame_id':ex['cloud_frames_by_index'][str(i)],'unit':'m','clock_id':'rosbag_receipt','time_s':float(row['time_s']),'capture_time_s':float(row['sensor/header_time']),'capture_clock_id':'ros_header_unverified_vs_bag','source_index':i,'tolerance_steps':0} for i,row in enumerate(csv.DictReader((bag/'lidar.csv').open()))]
  run['metadata']['sensor_note']='당시 실제 LiDAR XYZ 전체 프레임입니다. 센서 좌표 그대로 보며, 같은 시점의 관절/URDF 자세·맵 정합은 미기록입니다. 하드웨어 sequence는 미수집이므로 센서 전송 누락률은 계산하지 않습니다.'
  run['metadata']['sequence_semantics']='extraction_index_not_hardware_sequence'
 S.save_run(run);bagRuns[slug]=run;records.append({'id':run['id'],'name':run['name'],'rows':run['rows'],'type':'independent_historical_sensor'})
from backend.recordings import import_sensor_asset
height=import_sensor_asset(S,pid,Path('/home/hyeon/HandStand/artifacts/lidar_analysis/go2_handstand_flat_elevation/elevation_memory_map.npz'),{'name':'실기 · 누적 높이맵 · 별도 참고','context':'LiDAR bag의 2~55초 누적 결과. actor 직접 입력이 아니며 현재 시뮬/위치 유지 시험과 정합되지 않았습니다.','role':'reference','time_alignment':'not_aligned'})
training=Path('/home/hyeon/HandStand/logs/rsl_rl/unitree_go2_handstand_v52_command_transition/2026-09-08_23-04-48_v52_model17099_interactive_command_transitions_ft2000/events.out.tfevents.1788876301.hyeon.3467911.0')
shutil.copy2(training,BUNDLE/'events.out.tfevents.v53_source')
trains=import_tensorboard(S,pid,BUNDLE/'events.out.tfevents.v53_source')
for train in trains:
 train['name']='V5.3 model19098 · 원래 학습 기록'+(' · 경과 초' if train['axis']=='elapsed_seconds' else ' · 업데이트');train['metadata'].update(name=train['name'],context=POLICY['training_note'],original_path=str(training),original_sha256=digest(training));S.save_run(train)
train=next(t for t in trains if t['axis']=='update')
POLICY['preferred_run_id']=sim['id'];S.save_policy(POLICY)
sim['metadata']['paired_playback']={'start_time_s':0.,'end_time_s':32.,'samples':1601,'source':'same fresh simulation rollout'}
sim['metadata']['display_note']='새 MuJoCo 기록입니다. 위치 보정에는 시뮬 정답 위치를 사용했고, 점군은 표시용 raycast입니다. 실제 Point-LIO 시험은 아래 실기 실행을 선택하세요.'
S.save_run(sim)
for run in physical:
 run['metadata']['display_note']='당시 실제 Go2 + Point-LIO 위치 보정 로그입니다. 이 시험의 영상·몸체 XYZ/quaternion은 미수집이며, 별도 LiDAR bag과 동기화하지 않았습니다.'
 run['metadata']['missing']+=['235차원 정책 입력 원본','모터 전류·온도']
 for signal in run['signals']:
  for prefix,quantity in [('q_art_','position'),('dq_art_','velocity'),('target_art_','target'),('tau_est_art_','torque')]:
   if signal['name'].startswith(prefix):
    joint=ART[int(signal['name'][len(prefix):])];signal.update(joint=joint,quantity=quantity,display_name=joint_label(joint)+' · 원본 '+{'position':'각도','velocity':'속도','target':'목표','torque':'추정 토크'}[quantity])
 aliases={'elapsed_s':'time_s',**{'w'+a:'base/w'+a for a in 'xyz'},**{'a'+a:'imu/a'+a for a in 'xyz'},**{'position_hold_'+key:'position_hold/'+key for key in hold_keys}}
 for art,j in enumerate(ART):
  for prefix,q in [('q_art_','position'),('dq_art_','velocity'),('tau_est_art_','torque'),('target_art_','target')]:aliases[prefix+str(art)]=f'joint/{j}/{q}'
 run['metadata']['raw_signal_aliases']=aliases
 run['metadata']['original_fields_note']='원본 CSV의 모든 숫자는 trace/원본 다운로드에 보존했습니다. 같은 값의 articulation/한국어 관절 별칭은 기본 신호 목록에서 중복 표시하지 않습니다.'
 run['signals']=[signal for signal in run['signals'] if signal['name'] not in aliases]
 for signal in run['signals']:
  if signal['name']=='hold_latched':signal.update(display_name='물구나무 유지 확인',category='사건',unit='bool')
  if signal['name'].startswith('raw_action_policy_'):signal.update(display_name='정책 출력 · '+joint_label(JOINTS[int(signal['name'].rsplit('_',1)[1])]),category='정책 출력')
 file=S.register_file(pid,Path(run['source']['path']).parent/'original.csv');run['metadata']['artifacts']=[{'label':'당시 실물 diagnostic CSV 원본','file_id':file['id']}];S.save_run(run)
for run in bagRuns.values():
 run['metadata']['display_note']='당시 별도89초 센서 시험의 원본입니다. 위 위치 유지2회 및 새 시뮬과 다른 실행이며, 토픽별 원래 수집 주기를 유지했습니다.'
 file=S.register_file(pid,Path(ex['source']));run['metadata']['artifacts']=[{'label':'당시 전체 ROS bag 원본 · 62MB','file_id':file['id']}];S.save_run(run)
manager=LiveManager(S);profile=next((x for x in manager.configs(pid) if x['label']=='V5.4 · Go2 실물 연결 준비'),None)
if not profile:profile=manager.save({'policy_id':pid,'reference_run_id':sim['id'],'label':'V5.4 · Go2 실물 연결 준비','mapping_confirmed':False,'topics':{'lowstate':'/lowstate','odom':'','image':'','points':'/utlidar/cloud','imu':'','joint_states':'','tf':'','policy':''}})
figspecs=[{'kind':'signals','title':'실물 Point-LIO · 전후 위치 오차','caption':'당시 위치 유지2회의 실제 로그입니다. 각각 다른 실행 시각이며 같은 궤적의 paired 비교가 아닙니다.','condition':'V5.4/model19098 · 보정 active · 각 실행 약53초/156초','source_note':'V5.4 MANIFEST가 가리키는 실제 diagnostic CSV의 forward_error_m','curves':[{'run_id':r['id'],'field':'position_hold/forward_error_m','label':f'실물 {i+1}회차'} for i,r in enumerate(physical)]},{'kind':'signals','title':'실물 Point-LIO · 적용한 보정 속도','caption':'Point-LIO 위치 오차에 따라 원래 보정기가 적용한 전후 속도 명령입니다. 모터 속도나 몸체 실측 속도가 아닙니다.','condition':'수동 명령 해제 후 제자리 유지 구간에서만 작동','source_note':'같은 실제 diagnostic CSV의 applied_command_x','curves':[{'run_id':r['id'],'field':'position_hold/applied_command_x','label':f'실물 {i+1}회차'} for i,r in enumerate(physical)]}]
for spec in figspecs:
 if not any(f['title']==spec['title'] for f in list_figures(S,pid)):create_figure(S,pid,spec,[DATA])
# Keep one page for this policy. Recordings, sensors and figures remain in its tabs.
from v18_navigation import ensure_single_page
ensure_single_page(S,pid,sim['id'])
(DATA/'featured-policy.json').write_text(json.dumps({'id':pid}));report={'policy_id':pid,'simulation_run_id':sim['id'],'records':records,'training_run_id':train['id'],'reference_height_run_id':height['id'],'live_source_id':profile['id'],'live_source_started':False,'real_robot_connected':False,'figure_specs':figspecs};(ROOT/'artifacts/v18-registered.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False),flush=True)
