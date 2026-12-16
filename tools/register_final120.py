"""Package fresh recordings and the full frozen final policy for this dashboard."""
from pathlib import Path
import csv,json,shutil,sys
from xml.etree import ElementTree as ET
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,DATA,digest,read_config
from backend.importer import import_bundle,import_csv
from backend.identity import execution_identity
from backend.sessions import import_session
from backend.semantics import joint_label

ROOT=Path(__file__).resolve().parents[1];RESEARCH=Path('/home/hyeon/HandStand');CAPTURE=DATA/'captures/final120-20261028'
def main():
    plan=json.loads((CAPTURE/'PLAN.json').read_text());store=Store();bundle=DATA/'policies/go2-final-connected-ppo120';bundle.mkdir(parents=True,exist_ok=True)
    policy_source=RESEARCH/'logs/repeatable_unit_terrain_context_fresh400_20261012/export_versioned_start/policy.onnx'
    (bundle/'exported').mkdir(exist_ok=True);shutil.copy2(policy_source,bundle/'exported/policy.onnx')
    (bundle/'params').mkdir(exist_ok=True);shutil.copy2(plan['deploy'],bundle/'params/deploy.yaml')
    sourcePPO=Path(plan['checkpoint']).parent
    ppo_plan=json.loads((sourcePPO/'PLAN.json').read_text())
    stack=[]
    components=[('A','기본 행동 정책',policy_source,547),('FR fit100','착지 회복 보정',RESEARCH/'logs/A_precovery_connection_20261015/role_scope_verified/fixed_FR_plain100.pt',583),
                ('R40','보존된 출발 보정',RESEARCH/'logs/A_output_reproduction_20261015/memory_PPO/update_40.pt',None),
                ('연결 PPO120','과정 이력 기반 연결 보정',Path(plan['checkpoint']),594)]
    (bundle/'components').mkdir(exist_ok=True)
    for name,label,path,dim in components:
        target=bundle/'components'/f'{name.replace(" ","-")}{path.suffix}';shutil.copy2(path,target)
        stack.append({'name':name,'label':label,'input_dim':dim,'output_dim':12,'source':str(path),'sha256':digest(path),'copy':str(target)})
    manifest={'release':'Go2 · 최종 연결 PPO120','policy':{'control_period_s':.02},'scope':'A + FR fit100 + preserved R40 + connected PPO120; ONNX file is A only','seed':42}
    (bundle/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    (bundle/'params/agent.yaml').write_text('seed: 42\nobs_groups:\n  policy: [actor]\nalgorithm:\n  class_name: PPO\n')
    shutil.copy2(sourcePPO/'PLAN.json',bundle/'CONNECTED_TRAINING_PLAN.json');shutil.copy2(sourcePPO/'training.jsonl',bundle/'training.jsonl')
    policy=import_bundle(store,bundle,manifest['release'],training=False);policy.update({'featured':True,'algorithm':'PPO','execution_stack':stack,
       'stack_note':'A 기본망 + FR 회복 보정 + R40 출발 보정 + 연결 PPO120을 모두 사용한 실행입니다. 아래 ONNX 구조는 A 기본망입니다.',
       'training_note':'연결 잔차의 실제120업데이트 기록입니다. 조건부 학습 rollout의 성과를 전체 시작 평가 성공률로 해석하지 않습니다.',
       'runtime_contract':{'height_grid':{'shape':[21,13],'cells':273,'scale':5,'clip_height_m':.2,'reference':'grid_maximum','source_type':'known_simulation_terrain','group':'actor','source':'mujoco_fixed_stair_height_grid','input_slice':[235,508]}},
       'provenance':{'capture_plan':plan,'full_stack':stack,'training_plan':str(bundle/'CONNECTED_TRAINING_PLAN.json')}})
    deploy=read_config(Path(plan['deploy']));policy['observation_specs']=[{'group':'actor','name':n,'func':n,**v} for n,v in deploy.get('observations',{}).items() if isinstance(v,dict)]
    for old in store.policies():
        if old['id']!=policy['id'] and old.get('featured'):old['featured']=False;store.save_policy(old)
    store.save_policy(policy)
    joints=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]
    ids=[]
    for case in (2,1):
        source=CAPTURE/f'case{case}';root=DATA/'sessions'/f'final120-case{case}';root.mkdir(parents=True,exist_ok=True)
        outcome=json.loads((source/'RESULT.json').read_text());video=json.loads((source/'VIDEO.json').read_text())
        with np.load(source/'rollout.npz') as z:raw={k:z[k][:,0].copy() for k in z.files}
        m=raw['mechanical'];s=raw['states'];obs=raw['obs'];n=len(s);times=s[:,40]-s[0,40]
        columns={};specs={}
        def add(name,values,label,unit='',category='기타',description='',provenance='recorded_sim_state',**extra):
            columns[name]=values;specs[name]={'display_name':label,'unit':unit,'category':category,'description':description,'provenance':provenance,**extra}
        add('time_s',times,'정책 실행 시각','s','시간')
        for i,axis in enumerate('xyz'):add('base/'+axis,m[:,i],'몸체 위치 '+axis.upper(),'m','몸 상태',frame_id='world')
        for i,axis in enumerate('xyzw'):add('base/q'+axis,m[:,[4,5,6,3][i]],'몸체 회전 '+axis,'','몸 상태',frame_id='world')
        for i,axis in enumerate('xyz'):
            add('base/v'+axis,m[:,7+i],'세계 기준 몸체 속도 '+axis.upper(),'m/s','몸 상태',frame_id='world')
            add('base/w'+axis,m[:,10+i],'세계 기준 몸체 각속도 '+axis.upper(),'rad/s','몸 상태',frame_id='world')
        for i,name in enumerate(joints):
            for q,values,unit,label in [('position',m[:,13+i],'rad','기록 각도'),('velocity',m[:,25+i],'rad/s','관절 속도'),('target',m[:,52+i],'rad','직전 구간 적용 목표'),
                                      ('error',m[:,52+i]-m[:,13+i],'rad','목표 − 기록 각도'),('torque',raw['drive'][:,12+i],'N·m','물리엔진 관절 구동 토크')]:
                add(f'joint/{name}/{q}',values,joint_label(name)+' · '+label,unit,'관절','목표/구동 토크는 직전20ms 구간의 기록입니다. qfrc_actuator는 엔진 구동 힘이며 실기 추정 토크가 아닙니다.' if q=='torque' else '상태 표본과 직전 구간 목표를 비교합니다.',provenance='derived' if q=='error' else 'recorded_sim_state',joint=name,quantity=q)
            add(f'drive/{name}/requested_torque',raw['drive'][:,i],joint_label(name)+' · 모터 요청 토크','N·m','구동','직전 물리 substep의 ctrl. 실제 포화 뒤 joint torque와 구분합니다.',joint=name,quantity='requested_torque')
            add(f'drive/{name}/sensor_torque',raw['drive'][:,24+i],joint_label(name)+' · 시뮬 토크 센서','N·m','구동','원래 mjData의 jointactuatorfrc 센서값. 실물 측정이 아니며 sensor/cache timing을 유지합니다.',joint=name,quantity='sensor_torque')
        for leg_i,leg in enumerate(['FR','FL','RR','RL']):
            add('contact/'+leg,m[:,37+leg_i],joint_label(leg+'_foot')+' · 접촉력','N','접촉','발의 normal force 합')
            for i,axis in enumerate('xyz'):
                add(f'foot/{leg}/position_{axis}',raw['feet'][:,leg_i,i],joint_label(leg+'_foot')+' 위치 '+axis,'m','접촉',frame_id='world')
                add(f'foot/{leg}/velocity_{axis}',raw['feet'][:,leg_i,3+i],joint_label(leg+'_foot')+' 속도 '+axis,'m/s','접촉','발 geom 중심 속도. 정확한 접촉점의 상대 미끄럼 속도와는 다릅니다.',frame_id='world')
        for i,leg in enumerate(['FL','FR']):
            add(f'contact/{leg}_vertical_peak',s[:,89+i],joint_label(leg+'_foot')+' · 2ms 접촉 피크','N','접촉','직전20ms 구간에서2ms마다 계산한 수직 접촉력 최댓값. 충격량이 아닙니다.')
        for name,col,label in [('fallen',36,'기록된 넘어짐'),('collision',37,'기록된 충돌')]:add(name,s[:,col],label,'bool','사건')
        add('phase/native_mode',s[:,0],'원래 제어기의 동작 단계','','사건','원래 bridge의 mode 코드입니다. 성공/실패 판정과 동일하지 않습니다.')
        add('phase/observed_tread',raw['current'],'보정기가 관측한 현재 단','','사건')
        for key,label in [('pair','양발 지지 확인'),('recovery','회복 확인'),('sequence','정상 재출발 성공'),('exit','단 벗어남')]:
            add('phase/first_'+key,raw['event_'+key][:,0].astype(float),'첫 단 · '+label,'bool','사건','기존 Aligned/SequenceLedger 기준을 새 기록에 적용한 판정입니다.',provenance='derived')
        grid=obs[:,235:508]
        for name,values,label,unit in [('min',grid.min(1)/5,'높이 입력 최솟값','m'),('max',grid.max(1)/5,'높이 입력 최댓값','m'),('range',(grid.max(1)-grid.min(1))/5,'높이 입력 범위','m')]:
            add('height_grid/'+name,values,label,unit,'주변 인식','실제273입력을5로 나눈 최고높이 기준 상대값 요약. 절대 세계 높이가 아닙니다.',provenance='derived')
        for k in ('base_action','H','R','extra','action_next'):
            for i in range(12):add(f'action/{k}/{i:02d}',raw[k][:,i],{'base_action':'A 기본 출력','H':'회복 보정','R':'출발 보정','extra':'연결 PPO120 보정','action_next':'다음 구간 최종 출력'}[k]+f' [{i}]','','정책 출력','정책 내부 articulation 순서이며 SDK 관절 순서와 다릅니다. source deploy의 joint_ids_map을 확인하세요.')
        for i in range(547):
            part='본체·이력' if i<235 else '지형 높이' if i<508 else '착지 입력' if i<514 else '전환 입력'
            add(f'policy_input/{i:03d}',obs[:,i],f'{part} 입력 [{i}]','','관측 입력','다음 명령을 생성할 때 실제 전달된547차원 벡터의 원본값입니다. 전처리된 입력값으로 물리 단위와 동일하지 않습니다.')
        with (root/'trace.csv').open('w',newline='') as f:
            writer=csv.writer(f);writer.writerow(['env_id','episode_id','step',*columns]);writer.writerows([0,0,i,*[float(v[i]) for v in columns.values()]] for i in range(n))
        shutil.copy2(source/'mujoco.mp4',root/'mujoco.mp4');shutil.copy2(source/'rollout.npz',root/'rollout.npz')
        urdf=root/'robot';urdf.mkdir(exist_ok=True);shutil.copy2('/home/hyeon/unitree_ros/robots/go2_description/urdf/go2_description.urdf',urdf/'go2.urdf');shutil.copytree('/home/hyeon/unitree_ros/robots/go2_description/dae',urdf/'dae',dirs_exist_ok=True)
        xml=ET.parse(plan['scene']);xml.find('compiler').set('meshdir','meshes');scene=root/'scene';(scene/'meshes').mkdir(parents=True,exist_ok=True)
        for mesh in xml.findall('.//asset/mesh'):
            p=Path('/home/hyeon/unitree_mujoco/unitree_robots/go2/assets')/mesh.get('file');shutil.copy2(p,scene/'meshes'/p.name)
        xml.write(scene/'scene.xml',encoding='utf-8',xml_declaration=True)
        boxes=[{'name':g.get('name','box'),'center':list(map(float,g.get('pos','0 0 0').split())),'half_size':list(map(float,g.get('size').split()))} for g in xml.findall('./worldbody/geom') if g.get('type')=='box']
        np.savez_compressed(root/'state.npz',steps=np.arange(n),times=times,root_wxyz=m[:,:7],positions=m[:,13:25],joint_names=np.array(joints))
        result_label='성공 · 첫 단 회복·재출발' if case==2 else '실패 · 첫 단 양발 지지 미성립'
        events=[{'env':'0','episode':'0','step':step,'label':{'entry':'첫 단 첫발 접촉 확인','pair':'첫 단 양발 지지 확인','recovery':'첫 단 회복 완료','departure':'첫 단 정상 재출발'}[key],'origin':'strict_recorded_evaluation'} for key,step in outcome['event_steps'].items() if step>=0]
        default_step=outcome['event_steps']['entry'];start,end=float(video['frame_times'][0]),float(video['frame_times'][-1])
        metadata={'name':result_label+f' · case{case}','context':'새 MuJoCo 실행 · 최종 A+FRfit100+R40+연결PPO120 전체 사용 · 선택 사례로 전체 성공률 아님',
                  'conditions':{'terrain':'7cm / 36cm · 실제3단','friction':.4,'physics_dt':.002,'control_dt':.02,'native_rng_seed':outcome['native_rng_seed'],'leader':'FL'},
                  'outcome':outcome,'outcome_label':result_label,'outcome_scope':'첫 단의 엄격 회복·정상 재출발. 이후 모든 단의 성공을 뜻하지 않습니다.',
                  'default_step':default_step,'analysis_window_s':[start,end],'missing':['실행 보상(학습 보상과 별개)','모터 전류·온도','실물 LiDAR·카메라 원본','Isaac Sim 영상'],
                  'state_timing':plan['timing'],'time_alignment':'recorded_step','full_actor_input':547,'native_height_input':273,
                  'source_trace_sha256':digest(source/'rollout.npz'),'full_stack_hashes':{s['name']:s['sha256'] for s in stack}}
        document={'schema_version':1,'policy_id':policy['id'],'model_sha256':policy['model_source']['sha256'],'execution_identity':execution_identity(policy),'trace':'trace.csv','signal_specs':specs,'metadata':metadata,
                  'robot':{'urdf':'robot/go2.urdf','packages':{'go2_description':'.'},'label':'Go2 · 새 MuJoCo 기록','joints':[{'name':j,**{q:f'joint/{j}/{q}' for q in ('position','target','velocity','torque')}} for j in joints],
                           'base_pose':{'position':['base/x','base/y','base/z'],'quaternion_xyzw':['base/qx','base/qy','base/qz','base/qw']},'scene_boxes':boxes},
                  'events':events,'media':[{'path':'mujoco.mp4','source':'MuJoCo','label':'새 실행 · 첫 단 '+('성공' if case==2 else '실패'), 'env':'0','episode':'0',**{k:video[k] for k in ('fps','duration','start_time','frame_times')},'playback_rate':1,'alignment':'verified_fresh_rollout_states'}],
                  'replay':{'state':'state.npz','scene':'scene/scene.xml','env':'0','episode':'0'}}
        (root/'session.json').write_text(json.dumps(document,ensure_ascii=False,indent=2));run=import_session(store,root)
        frames=[];sensor=root/'height_input';sensor.mkdir(exist_ok=True)
        for i in range(n):
            path=sensor/f'{i:04d}.npz';np.savez_compressed(path,elevation_m=grid[i].reshape(21,13)/5,x=np.arange(21)*.05-.25,y=np.arange(13)*.05-.30)
            frames.append({'id':'policy_height','kind':'elevation','role':'policy_input','file':store.register_file(policy['id'],path),'step':i,'env':'0','episode':'0','unit':'m','frame_id':'native_yaw_aligned_relative_grid','time_s':float(times[i]),'clock_id':'mujoco_policy_relative','sequence':i,'tolerance_steps':0})
        rawfile=store.register_file(policy['id'],root/'rollout.npz')
        run['sensor_frames']=frames;run['metadata']['artifacts']=[{'label':'전체 입력·보정망 입력·신호 NPZ','file_id':rawfile['id']}]
        run['metadata']['sensor_note']='같은 실행의 실제273개 입력을5로 나눈 상대 높이입니다. 최고높이가0이며 절대 세계 높이/실물 LiDAR가 아닙니다.'
        store.save_run(run);ids.append(run['id']);print('RUN',run['id'],metadata['name'],len(specs),'channels',flush=True)
    # The current user should land on the first-tread success record.
    policy['preferred_run_id']=ids[0];store.save_policy(policy)
    rows=[json.loads(line) for line in (sourcePPO/'training.jsonl').read_text().splitlines()]
    names=['actor_samples','episodes','rollout_successes','actor_gradient','reward_mean','elapsed_s']
    training_csv=bundle/'training.csv'
    with training_csv.open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['env_id','episode_id','step',*names]);w.writerows(['learner','0',r['update'],*[r.get(k) for k in names]] for r in rows)
    train=import_csv(store,policy['id'],training_csv,{'name':'연결 PPO120 · 실제 추가학습','context':policy['training_note']});train.update({'kind':'training','axis':'update'})
    labels={'actor_samples':'학습에 사용한 행동 표본 수','episodes':'학습 rollout 에피소드 수','rollout_successes':'이번 학습 rollout의 성공 수','actor_gradient':'actor gradient 기록','reward_mean':'학습 rollout 평균 보상','elapsed_s':'학습 경과 시간'}
    train['signals']=[s|{'display_name':labels[s['name']],'category':'학습','description':policy['training_note'],'unit':'s' if s['name']=='elapsed_s' else '개' if s['name'] in ['actor_samples','episodes','rollout_successes'] else ''} for s in train['signals']];store.save_run(train)
    (DATA/'featured-policy.json').write_text(json.dumps({'id':policy['id']}))
    (ROOT/'artifacts/v8-final-policy.json').write_text(json.dumps({'policy_id':policy['id'],'run_ids':ids,'training_id':train['id'],'stack':stack},ensure_ascii=False,indent=2))
    print('POLICY',policy['id'],flush=True)
if __name__=='__main__':main()
