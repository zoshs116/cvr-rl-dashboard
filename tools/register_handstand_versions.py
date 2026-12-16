"""One comparison page, two verified policy versions, eight timed scenes."""
from pathlib import Path
import csv
import json
import shutil
import sys
import time

import numpy as np

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.core import Store,digest,uid
from backend.identity import execution_identity
from backend.sessions import import_session
from backend.semantics import joint_label
from backend.figures import create_figure,list_figures
from backend.workspace_tree import get_workspace,apply_action
from tools.evaluate_handstand_versions import STUDY,RESEARCH,OLD,NEW,EXPECTED,write

PAGE='한 단 하강 · 연결 PPO120 vs source250'
POLICY=uid('handstand-versions-20261113')
JOINTS=[f'{leg}_{joint}_joint' for leg in ['FR','FL','RR','RL'] for joint in ['hip','thigh','calf']]
SCOPE='두 전체 실행 시스템 비교입니다. 지형·시작 난수·성공 기준은 공통이며 CPU float64 / GPU Warp float32, 지원 명령과 정책 입력 구성은 다릅니다. 가중치만의 효과로 해석하지 않습니다.'
CRITERION='실제 반대발 지지와 순차 하강 후, 진입 4.5초 이내 1초 회복을 확인하고 추가 2초 지지를 보존합니다.'

def scene_boxes(cm):
    return [dict(name='upper_tread',center=[-1.75,0,-.10],half_size=[2.25,.75,.10],color=[175,184,195]),
            dict(name='lower_floor',center=[0,0,-cm/100-.025],half_size=[20,20,.025],color=[224,234,242])]

def versions(store):
    lineage=json.loads((RESEARCH/'logs/isaac_mjlab_official_repro_20261105/S0_lineage/attempt02/LINEAGE.json').read_text())['export']
    from pathlib import Path
    assert digest(Path(lineage['path']))==lineage['sha']
    old_refs=json.loads((RESEARCH/'logs/presentation120_vs_event80_20261030_v2/PLAN.json').read_text())['hashes']
    for path,value in old_refs.items():assert digest(Path(path))==value,(path,'original changed')
    variants=[]
    for version,model in [('ppo120',OLD),('source250',NEW)]:
        assert digest(model)==EXPECTED[version]
        stack=([{'name':Path(p).name,'sha256':value,'path':p} for p,value in old_refs.items()]
               if version=='ppo120' else [{'name':'source250 · 동결 prefix 포함','sha256':EXPECTED[version],'path':str(model)},
                    {'name':'Isaac model7895 기본 추론망','sha256':lineage['sha'],'path':lineage['path']}])
        variants.append(dict(id=version,name='연결 PPO120' if version=='ppo120' else 'source250 · 최근 선택본',
            description='A 기본망 + R40 + FRfit100 + 연결 PPO120의 원래 전체 경로입니다.' if version=='ppo120' else
                'Isaac 기본망과 동결 P128 경로 + 공통 관절 보정망 update250입니다. joint20/source384와 다릅니다.',
            model_source=store.register_file(POLICY,model),execution_stack=stack,control_dt=.02,
            runtime_contract={'physics_dt':.002,'height_grid':{'source_type':'analytic_policy_input','cells':273,'shape':[21,13]},
                'study_plan_sha256':digest(STUDY/'PLAN.json'),'version':version},
            input_summary='기본 547개 입력 → 전체 보정 경로 → 12개 행동' if version=='ppo120' else '기본망 547개 + 보정망 174개 입력 → 12개 관절 보정',
            runtime_summary='MuJoCo CPU · 원래 전진 명령 · 한 단 높이 입력' if version=='ppo120' else
                'MuJoCo-Warp GPU · 지지 후 명령 조정 · 기존 두 단 가정 높이 입력',
            config={'deployment':{'policy_version':version,'study_plan_sha256':digest(STUDY/'PLAN.json')}}))
    return variants

def register_run(store,policy,version):
    root=STUDY/'sessions'/version['id'];root.mkdir(parents=True,exist_ok=True)
    robot=root/'robot';robot.mkdir(exist_ok=True)
    shutil.copy2('/home/hyeon/unitree_ros/robots/go2_description/urdf/go2_description.urdf',robot/'go2.urdf')
    shutil.copytree('/home/hyeon/unitree_ros/robots/go2_description/dae',robot/'dae',dirs_exist_ok=True)
    specs={};episode_labels={};scene_specs={};media=[];events=[];frames=[];selection=[]
    heights=[7] if version['id']=='ppo120' else [7,8,9]
    trace=root/'trace.csv';writer=None
    with trace.open('w',newline='') as stream:
        for cm in heights:
            for outcome in ['success','failure']:
                episode=str(len(selection));source=STUDY/'scenes'/f'{version["id"]}_{cm:02d}_{outcome}'
                assert (source/'COMPLETED.json').exists(),source
                case=json.loads((source/'CASE.json').read_text());assessment=case['assessment']
                with np.load(source/'SAMPLES.npz') as z:raw={k:z[k].copy() for k in z.files}
                m=raw['mechanical'];high=raw['high'];obs=raw['obs'];times=raw['time_s'];n=len(times)
                blocks=high.reshape(-1,10,96)
                columns={}
                def add(name,values,label,unit='',category='기타',description='',provenance='recorded_sim_state',**extra):
                    columns[name]=np.asarray(values);specs[name]=dict(display_name=label,unit=unit,category=category,description=description,provenance=provenance,**extra)
                def previous(values):return np.r_[np.nan,np.asarray(values)]
                add('time_s',times,'물리 실행 시각','s','시간')
                for j,axis in enumerate('xyz'):
                    add('base/'+axis,m[:,j],'몸통 위치 '+axis.upper(),'m','몸 상태',frame_id='world')
                    add('base/v'+axis,previous(blocks[:,-1,5+j]),'몸통 속도 '+axis.upper(),'m/s','몸 상태','선택 시각 직전 2ms 물리 구간에서 기록했습니다.',frame_id='world')
                    add('base/w'+axis,previous(blocks[:,-1,8+j]),'몸통 각속도 '+axis.upper(),'rad/s','몸 상태',frame_id='world')
                for j,axis in enumerate('xyzw'):add('base/q'+axis,m[:,[4,5,6,3][j]],'몸통 회전 '+axis,'','몸 상태',frame_id='world')
                add('base/gravity_x',previous(blocks[:,-1,12]),'물구나무 자세 성분','','몸 상태','몸통 기준 중력 방향의 X 성분입니다.')
                for j,name in enumerate(JOINTS):
                    target=previous(blocks[:,-1,56+j]);torque=previous(blocks[:,-1,68+j])
                    for quantity,value,unit,text in [('position',m[:,13+j],'rad','관절 각도'),('velocity',m[:,25+j],'rad/s','관절 속도'),
                        ('target',target,'rad','직전 적용 목표'),('error',target-m[:,13+j],'rad','목표 − 각도'),('torque',torque,'N·m','적용 구동 명령')]:
                        add(f'joint/{name}/{quantity}',value,joint_label(name)+' · '+text,unit,'관절',
                            '토크는 시뮬레이터에 적용한 ctrl 명령입니다. 실물 토크 센서나 qfrc_actuator와 구분합니다.' if quantity=='torque' else '같은 평가에서 기록한 관절 자세와 적용 목표입니다.',
                            provenance='derived' if quantity=='error' else 'recorded_sim_state',joint=name,quantity=quantity)
                for j,leg in enumerate(['FR','FL','RR','RL']):
                    field=[85,84,94,95][j]
                    add('contact/'+leg,previous(blocks[:,:,field].mean(1)),leg+' 발 · 평균 지면 하중','N','접촉','직전 20ms 안의 실제 2ms 표본 10개 평균입니다.')
                    add('contact/'+leg+'_peak',previous(blocks[:,:,field].max(1)),leg+' 발 · 최대 지면 하중','N','접촉','직전 20ms 안의 실제 2ms 최대값으로 충격 누락을 줄입니다.',provenance='derived')
                for leg,index in [('FL',16),('FR',24)]:
                    for j,axis in enumerate('xyz'):
                        add(f'foot/{leg}/position_{axis}',previous(blocks[:,-1,index+j]),leg+' 발 위치 '+axis,'m','접촉',frame_id='world')
                        add(f'foot/{leg}/velocity_{axis}',previous(blocks[:,-1,index+3+j]),leg+' 발 속도 '+axis,'m/s','접촉','발 중심 속도이며 접촉점 미끄럼 속도와 다릅니다.',frame_id='world')
                add('contact/body_floor',previous(blocks[:,:,91].mean(1)),'몸통의 지면 하중','N','접촉')
                add('task/height_m',np.full(n,cm/100),'실제 단차 높이','m','작업 조건')
                for j in range(12):
                    add(f'action/raw/{j:02d}',np.r_[raw['action'][:,j],np.nan],f'다음 구간 정책 출력 [{j}]','','정책 출력',
                        '원래 정책 내부 출력 순서입니다. 적용 관절 목표·SDK 순서와 다릅니다.' if version['id']=='ppo120' else
                        'SDK 순서의 보정망 원본 출력입니다. 실제 관절 잔차는 0.06 × tanh(출력)입니다.')
                for j in range(547):add(f'policy_input/{j:03d}',obs[:,j],f'기본망 입력 [{j}]','','관측 입력','다음 제어 구간에 실제 전달된 전처리 입력입니다.')
                if 'residual_obs' in raw:
                    for j in range(raw['residual_obs'].shape[1]):add(f'residual_input/{j:03d}',raw['residual_obs'][:,j],f'보정망 입력 [{j}]','','관측 입력','추가 85개 context 입력은 원래 선택본 설정에 따라 0입니다.')
                for key,value,label in [('min',obs[:,235:508].min(1)/5,'최소 상대 높이 입력'),('max',obs[:,235:508].max(1)/5,'최대 상대 높이 입력')]:
                    add('height_grid/'+key,value,label,'m','주변 인식','실제 정책 격자를 원래 배율 5로 나눴습니다.',provenance='derived')
                evs=[('entry',assessment['entry'],'첫 아래 접촉'),('pair',assessment['pair'],'양발 아래 지지'),('recovery',assessment['settled_complete_time'],'1초 회복 확인')]
                for key,value,label in evs:
                    add('phase/'+key,(times>=value).astype(float) if value is not None else np.zeros(n),label,'bool','사건',CRITERION,provenance='derived')
                    if value is not None:events.append(dict(env='0',episode=episode,step=int(np.argmin(abs(times-value))),label=label,origin='fresh_2ms_scoring'))
                # Prefix/additional inputs differ by version, never by scene.
                names=list(columns)
                if writer is None:
                    writer=csv.writer(stream);writer.writerow(['env_id','episode_id','step',*names]);schema=names
                assert names==schema
                writer.writerows([0,episode,k,*[float(columns[key][k]) if np.isfinite(columns[key][k]) else '' for key in names]] for k in range(n))
                suffix='성공 · 순차 하강·지지 유지' if outcome=='success' else ('실패 · 착지 후 낙상' if assessment['pair'] is not None else '실패 · 아래 접촉 후 낙상')
                label=f'{cm}cm · {suffix}';episode_labels['0|'+episode]=label;scene_specs['0|'+episode]=scene_boxes(cm)
                selection.append(dict(episode=episode,label=label,**case))
                shutil.copy2(source/'mujoco.mp4',root/f'{episode}.mp4')
                clip=json.loads((source/'VIDEO.json').read_text());media.append({**clip,'path':f'{episode}.mp4','env':'0','episode':episode,'label':label})
                folder=root/'height_input'/episode;folder.mkdir(parents=True,exist_ok=True)
                for k in range(0,n,2):
                    path=folder/f'{k:04d}.npz'
                    np.savez_compressed(path,elevation_m=obs[k,235:508].reshape(21,13)/5,
                        x=np.arange(21)*.05-.25,y=np.arange(13)*.05-.30,
                        world_xyz=raw['grid_world'][k,:,:3].reshape(21,13,3),reference_height_m=raw['grid_reference'][k],input_pose_wxyz=raw['input_pose'][k])
                    frames.append(dict(id='policy_height',kind='elevation',role='policy_input',path=str(path.relative_to(root)),
                        step=k,env='0',episode=episode,time_s=float(times[k]),unit='m',frame_id='world',
                        clock_id='mujoco_physical',sequence=k,tolerance_steps=1,resolution=[21,13]))
    surface_matches=version['id']=='ppo120'
    sensor_note=('원래 배포 설정으로 계산된 정책 입력입니다. 21×13, 간격5cm, 크기1×0.6m입니다. 50Hz 원본 중 표시용25Hz를 저장했습니다. '
        +('한 단 물리 맵과 일치합니다.' if surface_matches else '주의: source250의 입력은 두 단을 가정하지만 실제 물리 맵은 한 단 뒤 평지입니다. 라이다 실측이 아닙니다.'))
    metadata=dict(name=version['name'],context='한 단 하강 · 같은 새 평가의 전체 영상·자세·신호',
        episode_labels=episode_labels,scene_assessments=selection,policy_version_id=version['id'],
        conditions={'map':'단차 하나 뒤 평지','friction':.4,'physics_dt':.002,'control_dt':.02},
        default_step=0,analysis_window_s=[3,25],time_alignment='recorded_step',
        state_timing='현재 표시 자세는 제어 경계의 qpos입니다. 하중·구동 명령은 직전 20ms 구간, 입력·원본 action은 다음 구간용입니다. 최초 직전 구간과 마지막 다음 action은 결측입니다.',
        sensor_note=sensor_note,missing=['실물 라이다·카메라','모터 전류·온도','Isaac Sim 영상','실행별 항목 보상'],
        sensor_world_overlay={'verified':True,'surface_matches_physics':surface_matches,'world_frame':'world',
            'pose_source':'exact cached policy input packet','height_source':'recorded analytic policy grid / 5 + actual maximum reference'},
        paired_playback={'start_time_s':3.,'end_time_s':25.},comparison_scope=SCOPE,
        model_sha256=version['model_source']['sha256'])
    doc=dict(schema_version=1,policy_id=POLICY,policy_version_id=version['id'],
        model_sha256=version['model_source']['sha256'],execution_identity=execution_identity(version),
        trace='trace.csv',signal_specs=specs,metadata=metadata,media=media,events=events,sensor_frames=frames,
        robot=dict(urdf='robot/go2.urdf',packages={'go2_description':'.'},label='Go2 · 같은 평가의 기록 자세',
            joints=[{'name':j,**{q:f'joint/{j}/{q}' for q in ['position','target','error','velocity','torque']}} for j in JOINTS],
            base_pose={'position':['base/x','base/y','base/z'],'quaternion_xyzw':['base/qx','base/qy','base/qz','base/qw']},
            scene_boxes=scene_boxes(7),scene_boxes_by_episode=scene_specs))
    write(root/'session.json',doc);run=import_session(store,root)
    # Label each context in APIs as well as selectors.
    for e in run['episodes']:e['label']=episode_labels[f'{e["env"]}|{e["episode"]}']
    store.save_run(run);return run

def main():
    for version,heights in [('ppo120',[7]),('source250',[7,8,9])]:
        for cm in heights:
            for outcome in ['success','failure']:assert (STUDY/'scenes'/f'{version}_{cm:02d}_{outcome}'/'COMPLETED.json').exists()
    store=Store();before=get_workspace(store)
    write(STUDY/'WORKSPACE_BEFORE.json',before)
    with store.connect() as c:
        backup=__import__('sqlite3').connect(STUDY/'CATALOG_BEFORE.sqlite3');c.backup(backup);backup.close()
    variant_specs=versions(store)
    write(STUDY/'VERSIONS.json',variant_specs)
    policy=dict(id=POLICY,root=str(STUDY),name=PAGE,kind='comparison',algorithm='PPO · 버전 비교',control_dt=.02,
        description='기존 연결 PPO120과 최근 선택본 source250의 한 단 하강을 비교합니다.',
        comparison_scope=SCOPE,policy_versions=variant_specs,inputs=[],outputs=[],config={},
        observation_specs=[],reward_specs=[],files=[],created_at=time.time(),
        evaluation_labels={'settled_functional_then2s':{'display_name':'순차 하강·회복·2초 지지 성공률 (%)','unit':'%'}})
    store.save_policy(policy)
    runs=[register_run(store,policy,v) for v in variant_specs]
    counts={};results=[]
    for version,heights in [('ppo120',[7]),('source250',[7,8,9])]:
        for cm in heights:
            cells=[STUDY/'evaluation'/f'{version}_{cm:02d}_{offset}'/'RESULT.json' for offset in [83713000,83714000]]
            docs=[json.loads(p.read_text()) for p in cells];success=sum(d['counts']['settled_functional_then2s'] for d in docs);n=sum(d['n'] for d in docs)
            counts[f'{version}_{cm}']={'successes':success,'trials':n}
            result=dict(version=version,height_cm=cm,successes=success,trials=n,success_rate=success/n,seed='83713000 / 83714000',
                protocol={'condition_id':f'single-{cm}cm','condition_label':f'{cm}cm · 한 단 뒤 평지','checkpoint_matches_selected':True,
                    'envs':n,'checkpoint':str(OLD if version=='ppo120' else NEW),
                    'success_definition':CRITERION,'comparison_scope':SCOPE,'groups':[83713000,83714000],'physics_dt':.002,'control_dt':.02},
                metrics={'settled_functional_then2s':100*success/n},name='연결 PPO120' if version=='ppo120' else 'source250',
                model_sha256=EXPECTED[version],sources=[{'path':str(p),'sha256':digest(p)} for p in cells])
            target=STUDY/f'EVALUATION_{version}_{cm}.json';write(target,result);store.save_evaluation(POLICY,target,result);results.append(result)
    write(STUDY/'RESULTS.json',dict(conditions=results,counts=counts,selected_scenes_are_not_denominator=True))
    charts=[dict(title='source250 · 7·8·9cm 한 단 성공률',keys=[('7cm','source250_7'),('8cm','source250_8'),('9cm','source250_9')]),
            dict(title='7cm 한 단 하강 · 연결 PPO120 vs source250',keys=[('연결 PPO120','ppo120_7'),('source250','source250_7')])]
    existing={f['title'] for f in list_figures(store,POLICY)}
    for chart in charts:
        if chart['title'] in existing:continue
        figure=create_figure(store,POLICY,dict(kind='success_rate',title=chart['title'],
            caption='새 시작 128회/조건 · 선택 영상과 분모를 분리했습니다. '+SCOPE,
            condition='한 단 뒤 평지 · μ=0.4 · 3초 기립 준비 + 22초 정책 실행',
            success_definition=CRITERION,
            source_note='2026-11-13 고정 정책 새 평가. 난수 offset 83713000 / 83714000 각64회. '+str(STUDY/'RESULTS.json')+
                ' · source250은 원래 두 단 가정 높이 입력을 유지했습니다.',
            groups=[{'label':label,**counts[key]} for label,key in chart['keys']]),[STUDY])
        # Register result files as explicit reproducible sources, not just text.
        figure['sources']=[store.register_file(POLICY,STUDY/'RESULTS.json')]+[store.register_file(POLICY,p) for p in sorted((STUDY/'evaluation').glob('*/RESULT.json'))]
        with store.connect() as c:c.execute('UPDATE figures SET document=? WHERE id=?',(json.dumps(figure,ensure_ascii=False),figure['id']))
    workspace=get_workspace(store);folder=next(n for n in workspace['nodes'] if n['kind']=='folder' and n['name']=='핸드스탠드 계단 하강')
    pages=[n for n in workspace['nodes'] if n.get('target',{}).get('policy_id')==POLICY]
    assert len(pages)==1
    page=pages[0];apply_action(store,dict(op='rename',id=page['id'],name=PAGE));apply_action(store,dict(op='move',id=page['id'],parent_id=folder['id']))
    # Retain the standard workspace page; set its concrete opening scene.
    with store.connect() as c:
        state=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0])
        node=next(n for n in state['nodes'] if n['id']==page['id']);first=runs[0]
        node['target']={'policy_id':POLICY,'view':'signals','run_id':first['id'],'sensor_id':first['id'],
                        'env':'0','episode':'0','step':0,'state':{'replayOpen':True,'mediaSource':'MuJoCo'}}
        state['revision']+=1;c.execute('UPDATE workspace_tree SET document=? WHERE id=1',(json.dumps(state,ensure_ascii=False),))
    write(STUDY/'REGISTERED.json',dict(policy_id=POLICY,page_id=page['id'],run_ids=[r['id'] for r in runs],
        episode_counts=[len(r['episodes']) for r in runs],counts=counts))
    print('REGISTERED',POLICY,page['id'],counts,flush=True)

if __name__=='__main__':main()
