"""Replace only the final policy's two recordings; preserve old files/metadata."""
from pathlib import Path
from xml.etree import ElementTree as ET
import csv,json,shutil,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,DATA,digest,read_config
from backend.identity import execution_identity
from backend.sessions import import_session
from backend.semantics import joint_label

ROOT=Path(__file__).resolve().parents[1];CAPTURE=DATA/'captures/single-drop-v11-20261028';POLICY='8d619640cc193b9110cb'

def main():
    store=Store();policy=store.policy(POLICY);plan=json.loads((CAPTURE/'PLAN.json').read_text());records=[]
    policy['config']['deployment']=read_config(Path(plan['deploy']));policy['runtime_contract']['height_grid']['map']='one actual7cm drop then flat lower floor';policy['provenance']['single_drop_capture']=plan;store.save_policy(policy)
    plan['cases']=[{k:json.loads((CAPTURE/slug/'RESULT.json').read_text())[k] for k in ['slug','offset','case','native_rng_seed','window_steps']} for slug in ('success','failure')]
    (CAPTURE/'PLAN.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
    prior=json.loads((ROOT/'artifacts/v9-final-recordings.json').read_text());replaced=[r['run_id'] for r in prior['runs']]
    archive=ROOT/'artifacts/v11-replaced-run-documents.json'
    if not archive.exists():archive.write_text(json.dumps([store.run(id) for id in replaced],ensure_ascii=False,indent=2))
    joints=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]
    for slug in ('success','failure'):
        source=CAPTURE/slug;root=DATA/'sessions'/f'single-drop-v11-{slug}';root.mkdir(parents=True,exist_ok=True)
        result=json.loads((source/'RESULT.json').read_text());ev=result['events'];videos=json.loads((source/'VIDEO.json').read_text())
        assert result['sequential'] and result['stable_2s'] if slug=='success' else ev['fall'] is not None
        with np.load(source/'rollout.npz') as z:full={k:z[k][:,0].copy() for k in z.files}
        first,last=result['window_steps'];steps=np.arange(first,last+1);raw={k:v[steps] for k,v in full.items()}
        m=raw['mechanical'];s=raw['states'];obs=raw['obs'];n=len(s);times=s[:,40]-full['states'][0,40]
        assert len(videos)==1 and videos[0]['source_steps']==steps.tolist() and videos[0]['frame_times']==times.tolist()
        specs={};columns={}
        def add(name,values,label,unit='',category='기타',description='',provenance='recorded_sim_state',**extra):
            columns[name]=values;specs[name]={'display_name':label,'unit':unit,'category':category,'description':description,'provenance':provenance,**extra}
        add('time_s',times,'정책 실행 시각','s','시간')
        for i,axis in enumerate('xyz'):
            add('base/'+axis,m[:,i],'몸체 위치 '+axis.upper(),'m','몸 상태',frame_id='world')
            add('base/v'+axis,m[:,7+i],'세계 기준 몸체 속도 '+axis.upper(),'m/s','몸 상태',frame_id='world')
            add('base/w'+axis,m[:,10+i],'세계 기준 몸체 각속도 '+axis.upper(),'rad/s','몸 상태',frame_id='world')
        for i,axis in enumerate('xyzw'):add('base/q'+axis,m[:,[4,5,6,3][i]],'몸체 회전 '+axis,'','몸 상태',frame_id='world')
        for i,name in enumerate(joints):
            for q,values,unit,label in [('position',m[:,13+i],'rad','기록 각도'),('velocity',m[:,25+i],'rad/s','관절 속도'),('target',m[:,52+i],'rad','직전 구간 적용 목표'),('error',m[:,52+i]-m[:,13+i],'rad','목표 − 기록 각도'),('torque',raw['drive'][:,12+i],'N·m','물리엔진 구동 토크')]:
                add(f'joint/{name}/{q}',values,joint_label(name)+' · '+label,unit,'관절','실제 상태와 직전 제어 구간 명령/토크를 구분합니다. 토크는qfrc_actuator이며 실물 추정이 아닙니다.','derived' if q=='error' else 'recorded_sim_state',joint=name,quantity=q)
            for quantity,index,label in [('requested_torque',i,'모터 요청 토크'),('sensor_torque',24+i,'시뮬 토크 센서')]:
                add(f'drive/{name}/{quantity}',raw['drive'][:,index],joint_label(name)+' · '+label,'N·m','구동','원래live mjData에서 읽은ctrl/토크센서이며 센서 갱신을 추가 호출하지 않았습니다.',joint=name,quantity=quantity)
        for j,leg in enumerate(['FR','FL','RR','RL']):
            add('contact/'+leg,m[:,37+j],joint_label(leg+'_foot')+' · 접촉력','N','접촉','발의normal force 합')
            for k,axis in enumerate('xyz'):
                add(f'foot/{leg}/position_{axis}',raw['feet'][:,j,k],joint_label(leg+'_foot')+' 위치 '+axis,'m','접촉',frame_id='world')
                add(f'foot/{leg}/velocity_{axis}',raw['feet'][:,j,3+k],joint_label(leg+'_foot')+' 속도 '+axis,'m/s','접촉','발geom중심속도. 접촉점 상대미끄럼속도와 다릅니다.',frame_id='world')
        for j,leg in enumerate(['FL','FR']):
            add('contact/'+leg+'_vertical_peak',s[:,89+j],joint_label(leg+'_foot')+' · 2ms 접촉 피크','N','접촉','직전20ms 안의2ms 적분 수직접촉력 최댓값. 충격량이 아닙니다.')
        for name,col,label in [('fallen',36,'기록된 넘어짐'),('collision',37,'기록된 충돌')]:add(name,s[:,col],label,'bool','사건')
        add('phase/native_mode',s[:,0],'원래 제어기 단계','','사건','원래 제어기 종료와 한 단 평지 회복 진단을 구별합니다.')
        add('phase/observed_tread',raw['current'],'관측된 현재 단','','사건')
        for key,label in [('first_lower','선행발 아래 지지'),('opposite_lift','후행발 들림 확인'),('opposite_lower','후행발 아래 지지'),('pair','양발 아래 지지'),('recovery','400ms 회복 확인'),('stable_2s','2초 안정 자세 유지'),('posture_loss','자세 이탈'),('fall','실제 낙상 확인')]:
            index=ev[key];add('phase/'+key,np.zeros(n) if index is None else (steps>=index).astype(float),label,'bool','사건','같은 새 실행의 실제 접촉/자세로 계산한 사건입니다.',provenance='derived')
        rec=ev['recovery'];add('phase/recovery_retained',np.zeros(n) if rec is None else (steps>=rec+25).astype(float),'회복 후0.5초 보존','bool','사건','400ms회복 이후0.5초 자세/비낙상 보존을 확인한 시각입니다.',provenance='derived')
        grid=obs[:,235:508]
        for key,values,label in [('min',grid.min(1)/5,'높이 입력 최솟값'),('max',grid.max(1)/5,'높이 입력 최댓값'),('range',(grid.max(1)-grid.min(1))/5,'높이 입력 범위')]:
            add('height_grid/'+key,values,label,'m','주변 인식','실제273입력을5로 나눈 최고높이 기준 상대값 요약입니다.',provenance='derived')
        for key,label in [('base_action','A 기본 출력'),('H','회복 보정'),('R','출발 보정'),('extra','연결 PPO120 보정'),('action_next','다음 구간 최종 출력')]:
            for j in range(12):add(f'action/{key}/{j:02d}',raw[key][:,j],f'{label} [{j}]','','정책 출력','정책내부articulation순서입니다. SDK순서와다르며부가보정은원래current2gate에따라이맵에서는0입니다.')
        for j in range(547):
            group='본체·이력' if j<235 else '지형 높이' if j<508 else '착지 입력' if j<514 else '전환 입력'
            add(f'policy_input/{j:03d}',obs[:,j],f'{group} 입력 [{j}]','','관측 입력','다음 명령을 계산할 때 실제 전달된 전처리 입력입니다.')
        with (root/'trace.csv').open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['env_id','episode_id','step',*columns]);w.writerows([0,0,int(step),*[float(v[row]) for v in columns.values()]] for row,step in enumerate(steps))
        shutil.copy2(source/'rollout.npz',root/'rollout.npz')
        urdf=root/'robot';urdf.mkdir(exist_ok=True);shutil.copy2('/home/hyeon/unitree_ros/robots/go2_description/urdf/go2_description.urdf',urdf/'go2.urdf');shutil.copytree('/home/hyeon/unitree_ros/robots/go2_description/dae',urdf/'dae',dirs_exist_ok=True)
        scene=root/'scene';(scene/'meshes').mkdir(parents=True,exist_ok=True);tree=ET.parse(plan['scene']);tree.find('compiler').set('meshdir','meshes')
        for mesh in tree.findall('.//asset/mesh'):
            path=Path('/home/hyeon/unitree_mujoco/unitree_robots/go2/assets')/mesh.get('file');shutil.copy2(path,scene/'meshes'/path.name)
        tree.write(scene/'scene.xml',encoding='utf-8',xml_declaration=True)
        upper=next(g for world in tree.findall('worldbody') for g in world.findall('geom') if g.get('name')=='upper_tread')
        boxes=[{'name':'upper_tread','center':list(map(float,upper.get('pos').split())),'half_size':list(map(float,upper.get('size').split())),'color':[174,182,190]},
               {'name':'lower_floor','center':[1,0,-.12],'half_size':[5,5,.05],'color':[241,243,246]}]
        np.savez_compressed(root/'state.npz',steps=steps,times=times,root_wxyz=m[:,:7],positions=m[:,13:25],joint_names=np.array(joints))
        label='성공 · 한 발씩 하강 → 안정 유지' if slug=='success' else '실패 · 착지 → 실제 낙상'
        event_labels={'first_contact':'선행발 첫 하부 접촉','first_lower':'선행발 아래 지지 확인','opposite_lift':'후행발 들림 확인','opposite_lower':'후행발 아래 지지 확인','pair':'양발 아래 지지 확인','recovery':'400ms 회복 확인','stable_2s':'2초 안정 자세 유지','posture_loss':'자세 이탈 확인','fall':'실제 낙상 확인'}
        events=[{'env':'0','episode':'0','step':int(ev[key]),'label':text,'origin':'verified_single_drop_events'} for key,text in event_labels.items() if ev[key] is not None and first<=ev[key]<=last]
        if rec is not None and first<=rec+25<=last:events.append({'env':'0','episode':'0','step':rec+25,'label':'회복 후0.5초 보존','origin':'verified_single_drop_events'})
        media=[]
        for video in videos:
            shutil.copy2(source/video['path'],root/video['path']);media.append({**video,'env':'0','episode':'0'})
        window=[videos[0]['frame_times'][0],videos[0]['frame_times'][-1]]
        outcome={'first_tread_success':slug=='success','first_tread_pair':ev['pair'] is not None,'first_tread_recovered':rec is not None,'assessment':result}
        metadata={'name':label,'context':'같은 최종 PPO120 · 실제7cm단차하나+하부평지 · 같은 새 실행의 영상/입력/토크/센서 · 선택 사례',
                  'conditions':{'terrain':'7cm 단차 하나 → 하부 평지','friction':.4,'control_dt':.02,'physics_dt':.002,'native_rng_seed':result['native_rng_seed'],'leader':result['leader']},
                  'outcome':outcome,'outcome_label':label,'outcome_scope':'같은 모델·맵·명령의 선택 사례. 성공은 실제 순차 하강 후 2초 안정 자세와 후속 동작, 실패는 하부 착지 뒤 실제 낙상을 확인했습니다. 전체 성공률을 뜻하지 않습니다.',
                  'default_step':int(first),'analysis_window_s':window,'time_alignment':'recorded_step','state_timing':plan['timing'],
                  'paired_playback':{'start_step':int(first),'end_step':int(last),'start_time_s':float(times[0]),'end_time_s':float(times[-1]),'rows':n,'shared_sources':['signals','pose','sensors','MuJoCo video'],'full_source_rows':len(full['states'])},
                  'missing':['실행 보상','모터 전류·온도','실물 LiDAR·카메라','Isaac Sim 영상'],
                  'sensor_note':'같은 실행에서 받은273개 입력을5로 나눈 상대 높이입니다. 같은 맵·Go2URDF와 실제 입력 계산pose/높이기준으로 세계 좌표에 표시합니다.',
                  'sensor_world_overlay':{'verified':True,'world_frame':'world','source_scene_sha256':digest(Path(plan['scene'])),'scene_copy_sha256':digest(scene/'scene.xml'),'pose_source':'exact cached articulation pose at547 observation computation','height_source':'recorded_grid_max_reference + actual processed_input/5','robot_urdf_sha256':digest(urdf/'go2.urdf')},
                  'recording_style':'same7895white_scene_FLorange_FRblue_overhead_VP9_50fps_continuous','source_trace_sha256':digest(source/'rollout.npz')}
        doc={'schema_version':1,'policy_id':POLICY,'model_sha256':policy['model_source']['sha256'],'execution_identity':execution_identity(policy),'trace':'trace.csv','signal_specs':specs,'metadata':metadata,
             'robot':{'urdf':'robot/go2.urdf','packages':{'go2_description':'.'},'label':'Go2 · 같은 실행 자세','joints':[{'name':j,**{q:f'joint/{j}/{q}' for q in ['position','target','error','velocity','torque']}} for j in joints],
                      'base_pose':{'position':['base/x','base/y','base/z'],'quaternion_xyzw':['base/qx','base/qy','base/qz','base/qw']},'scene_boxes':boxes},
             'events':events,'media':media,'replay':{'state':'state.npz','scene':'scene/scene.xml','env':'0','episode':'0'}}
        (root/'session.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2));run=import_session(store,root)
        wanted={digest(root/m['path']) for m in media}
        run['media']=[m for m in run['media'] if m['file']['sha256'] in wanted]
        frames=[];folder=root/'height_input';folder.mkdir(exist_ok=True)
        for i in range(n):
            path=folder/f'{i:04d}.npz';np.savez_compressed(path,elevation_m=grid[i].reshape(21,13)/5,x=np.arange(21)*.05-.25,y=np.arange(13)*.05-.30,
                world_xyz=raw['grid_world'][i,:,:3].reshape(21,13,3),reference_height_m=raw['grid_reference'][i],input_pose_wxyz=raw['input_pose'][i])
            frames.append({'id':'policy_height','kind':'elevation','role':'policy_input','file':store.register_file(POLICY,path),'step':int(steps[i]),'env':'0','episode':'0','unit':'m','frame_id':'world','time_s':float(times[i]),'clock_id':'mujoco_policy_relative','sequence':int(steps[i]),'tolerance_steps':0,'resolution':[21,13]})
        artifact=store.register_file(POLICY,root/'rollout.npz');run['sensor_frames']=frames;run['metadata']['artifacts']=[{'label':'대표 구간을 포함한 원본 전체 30초 NPZ','file_id':artifact['id']}];store.save_run(run)
        records.append({'slug':slug,'run_id':run['id'],'session_root':str(root),'events':result['events'],'videos':len(media),'rows':n,'window_steps':[int(first),int(last)],'window_times_s':window,'native_rng_seed':result['native_rng_seed']});print(records[-1],flush=True)
    policy['preferred_run_id']=records[0]['run_id'];policy['config']['deployment']=read_config(Path(plan['deploy']));policy['provenance']['single_drop_capture']=plan
    policy['runtime_contract']['height_grid']['map']='one actual7cm drop then flat lower floor';store.save_policy(policy)
    # Replace catalog entries only; preserve every old file and a full document backup.
    with store.connect() as connection:
        for id in replaced:connection.execute('DELETE FROM runs WHERE id=? AND policy_id=?',(id,POLICY))
    result={'policy_id':POLICY,'runs':records,'replaced_run_ids':replaced,'old_files_preserved':True,'archive':str(archive)}
    (ROOT/'artifacts/v11-final-recordings.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print('REPLACED',replaced,flush=True)
if __name__=='__main__':main()
