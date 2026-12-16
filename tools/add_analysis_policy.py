"""Import hash-verified historical state, never replay control or modify its source."""
from pathlib import Path
import csv,json,shutil,sys
import xml.etree.ElementTree as ET
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,DATA,digest
from backend.importer import import_bundle
from backend.sessions import import_session
from backend.semantics import joint_label

store=Store();source=Path('/home/hyeon/HandStand/artifacts/go2_handstand_v54_stair_reference_model7895_2026-10-06')
bundle=DATA/'policies'/'go2-7895-analysis'
if not bundle.exists():shutil.copytree(source,bundle,ignore=shutil.ignore_patterns('lineage'))
if not (bundle/'checkpoint').exists():shutil.copytree(source/'checkpoint',bundle/'checkpoint')
policy=import_bundle(store,bundle,'Go2 7895 · 통합 분석')
policy['featured']=True;policy['provenance']['dashboard_copy']={'source':str(source),'model_sha256':digest(source/'exported/policy.onnx'),'purpose':'실제 기록을 연결한 분석용 복사본, 정책 변경 없음'};store.save_policy(policy)
joints=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]
cases=[
 {'slug':'case76-9cm','name':'9cm 계단 · case76','index':44,'trace':'/home/hyeon/HandStand/logs/9cm_proper_step_search_20261016/model7895_remaining96/TRACE.npz','sha':'37deff911d484081d059fdb51019e14d4e7562003e07a909405c01c08b803614','scene':'/home/hyeon/HandStand/logs/9cm_stepwise_white_20261016/white_map_v2/stairs_9cm_white.xml','video':'/home/hyeon/Desktop/CVR_Figure/9cm_proper_step_20261016/9cm_one_by_one.webm','start':7.7,'duration':4.34,'events':[(385,'영상 시작'),(414,'왼쪽 앞발 아래 단 지지'),(467,'반대 앞발 아래 단 지지'),(554,'기록된 회복 시점'),(591,'기록된 출발 시점')]},
 {'slug':'case69-8cm','name':'8cm 계단 · case69','index':69,'trace':'/home/hyeon/HandStand/logs/clean_8_9_example_extension_20261016/h08_model7895/TRACE.npz','sha':'4f1eaf1b81eefff8a41c1f287f4efa047d14354e050aa27db3caff80767c526b','scene':'/home/hyeon/HandStand/logs/clean_8_9_example_extension_20261016/stairs_8cm_white.xml','video':'/home/hyeon/HandStand/logs/clean_8_9_example_extension_20261016/inspect_8_7895_69/8cm_one_step.webm','start':8.32,'duration':2.86,'events':[(416,'영상 시작')]},
]
for case in cases:
 root=DATA/'sessions'/case['slug'];root.mkdir(parents=True,exist_ok=True)
 trace=Path(case['trace']);assert digest(trace)==case['sha']
 with np.load(trace,allow_pickle=False) as data:
  mechanical=data['mechanical'][:,case['index'],:].copy();states=data['states'][:,case['index'],:].copy()
 # Remove frozen suffix after termination, keeping each increasing source timestamp once.
 valid=np.r_[True,np.diff(states[:,40])>1e-9];mechanical=mechanical[valid];states=states[valid];times=states[:,40]-states[0,40];steps=np.flatnonzero(valid)
 urdf_root=root/'robot';urdf_root.mkdir(exist_ok=True)
 shutil.copy2('/home/hyeon/unitree_ros/robots/go2_description/urdf/go2_description.urdf',urdf_root/'go2.urdf')
 shutil.copytree('/home/hyeon/unitree_ros/robots/go2_description/dae',urdf_root/'dae',dirs_exist_ok=True)
 xml=ET.parse(case['scene']);xml.find('compiler').set('meshdir','meshes');scene_root=root/'scene';scene_root.mkdir(exist_ok=True)
 for mesh in xml.findall('.//asset/mesh'):
  path=Path('/home/hyeon/unitree_mujoco/unitree_robots/go2/assets')/mesh.get('file');target=scene_root/'meshes'/path.name;target.parent.mkdir(exist_ok=True);shutil.copy2(path,target)
 xml.write(scene_root/'scene.xml',encoding='utf-8',xml_declaration=True)
 boxes=[{'name':g.get('name','box'),'center':list(map(float,g.get('pos','0 0 0').split())),'half_size':list(map(float,g.get('size').split()))} for g in xml.findall('./worldbody/geom') if g.get('type')=='box']
 boxes.append({'name':'floor','center':[1,0,-.32 if '9cm' in case['slug'] else -.29],'half_size':[5,2,.05]})
 specs={};columns={}
 def add(name,values,label,unit,category,description='',provenance='recorded_sim_state'):
  columns[name]=values;specs[name]={'display_name':label,'unit':unit,'category':category,'description':description,'provenance':provenance}
 add('time_s',times,'경과 시간','s','시간')
 for i,axis in enumerate('xyz'):add('base/'+axis,mechanical[:,i],'몸체 위치 '+axis.upper(),'m','몸 상태')
 for i,axis in enumerate(['x','y','z','w']):add('base/q'+axis,mechanical[:,[4,5,6,3][i]],'몸체 회전 '+axis,'','몸 상태','세계 좌표계, quaternion xyzw')
 for i,axis in enumerate('xyz'):
  add('base/v'+axis,mechanical[:,7+i],'세계 기준 속도 '+axis.upper(),'m/s','몸 상태')
  add('base/w'+axis,mechanical[:,10+i],'세계 기준 회전 속도 '+axis.upper(),'rad/s','몸 상태')
 robot_joints=[]
 for i,name in enumerate(joints):
  fields={q:f'joint/{name}/{q}' for q in ['position','velocity','target','error']};robot_joints.append({'name':name,**fields})
  for quantity,values,unit,label in [('position',mechanical[:,13+i],'rad','실제 각도'),('velocity',mechanical[:,25+i],'rad/s','실제 속도'),('target',mechanical[:,52+i],'rad','목표 각도'),('error',mechanical[:,52+i]-mechanical[:,13+i],'rad','목표 − 실제')]:
   add(fields[quantity],values,f'{joint_label(name)} · {label}',unit,'관절','post-integration 상태. 목표는 직전 전이에 적용한 명령입니다. 추종 오차는 목표−실제 파생값입니다.','derived' if quantity=='error' else 'recorded_sim_state')
 for i,leg in enumerate(['FR','FL','RR','RL']):add('contact/'+leg,mechanical[:,37+i],joint_label(leg+'_foot')+' · 접촉력','N','접촉','해당 발의 접촉 normal force 합')
 for name,column,label in [('fallen',36,'기록된 넘어짐 판정'),('collision',37,'기록된 충돌 판정')]:add(name,states[:,column],label,'','사건','원본 평가 코드가 기록한 판정입니다. 원인을 자동 진단하지 않습니다.')
 with (root/'trace.csv').open('w',newline='') as file:
  writer=csv.writer(file);writer.writerow(['env_id','episode_id','step',*columns]);writer.writerows([0,0,int(step),*[float(columns[n][i]) for n in columns]] for i,step in enumerate(steps))
 np.savez_compressed(root/'state.npz',steps=steps,times=times,root_wxyz=mechanical[:,:7],positions=mechanical[:,13:25],joint_names=np.array(joints))
 video=Path(case['video']);shutil.copy2(video,root/'mujoco.webm')
 document={'schema_version':1,'policy_id':policy['id'],'model_sha256':policy['model_source']['sha256'],'trace':'trace.csv','signal_specs':specs,'metadata':{'name':case['name'],'context':'실제 MuJoCo 상태 재생 · 전체 성공률을 뜻하지 않는 선택 사례 · 토크/전체 관측/실행 보상 미수집','conditions':{'terrain':case['name'].split(' · ')[0],'control_dt':.02,'source_case':case['index']},'source_trace':str(trace),'source_trace_sha256':case['sha'],'source_scene':case['scene'],'source_scene_sha256':digest(Path(case['scene'])),'source_video_sha256':digest(video),'missing':['토크','원본 행동','547차원 전체 입력','실행 보상','Isaac Sim 영상','카메라/라이다 원본'],'state_timing':'post-integration; target from preceding transition'},'robot':{'urdf':'robot/go2.urdf','packages':{'go2_description':'dae'},'label':'Go2 · 기록된 자세','joints':robot_joints,'base_pose':{'position':['base/x','base/y','base/z'],'quaternion_xyzw':['base/qx','base/qy','base/qz','base/qw']},'scene_boxes':boxes},'media':[{'path':'mujoco.webm','source':'MuJoCo','label':'검증된 원본 클립','env':'0','episode':'0','start_time':case['start'],'duration':case['duration'],'fps':50,'playback_rate':1,'alignment':'verified_source_frames'}],'events':[{'env':'0','episode':'0','step':step,'label':label,'origin':'source_annotation'} for step,label in case['events']],'replay':{'state':'state.npz','scene':'scene/scene.xml','env':'0','episode':'0'}}
 # package root is robot/, mesh filenames already include dae/.
 document['robot']['packages']={'go2_description':'.'}
 (root/'session.json').write_text(json.dumps(document,ensure_ascii=False,indent=2))
 run=import_session(store,root);print(case['name'],run['id'],run['rows'])
print('POLICY',policy['id'])
(DATA/'featured-policy.json').write_text(json.dumps({'id':policy['id']}))
