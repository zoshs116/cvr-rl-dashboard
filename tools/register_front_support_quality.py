"""Add separate verified joint20/event80 records; never replace existing entries."""
from pathlib import Path
import copy,csv,json,shutil,sqlite3,sys,hashlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,DATA,digest,dumps,read_config
from backend.importer import import_bundle
from backend.identity import execution_identity
from backend.sessions import import_session
from backend.workspace_tree import apply_action
from backend.figures import create_figure

ROOT=Path(__file__).resolve().parents[1];RESEARCH=Path('/home/hyeon/HandStand')
CAP=RESEARCH/'logs/joint20_step_quality_20261101';REPAIR=RESEARCH/'logs/front_support_repair_20261101'
ART=ROOT/'artifacts/front-support-quality-20261101'
NAME={'joint20':'Go2 · 한 단 앞발지지 회복 / 관절 PPO20','event80':'비교 · 한 단 사건 PPO80'}
JOINTS=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]


def snapshot(db):
    c=sqlite3.connect(db);out={}
    for (table,) in c.execute("select name from sqlite_master where type='table'"):
        if table.startswith('sqlite_'):continue
        #Tables are existing SQLite identifiers, not user-provided SQL fragments.
        out[table]=[list(row) for row in c.execute(f'SELECT * FROM "{table}"')]
    c.close();return out


def main():
    ART.mkdir(exist_ok=False);before=snapshot(DATA/'catalog.sqlite3')
    (ART/'CATALOG_BEFORE.json').write_text(json.dumps(before,ensure_ascii=False))
    con=sqlite3.connect(DATA/'catalog.sqlite3');backup=sqlite3.connect(ART/'catalog_before.sqlite3');con.backup(backup);backup.close();con.close()
    store=Store();quality=json.loads((CAP/'QUALITY_REVIEW.json').read_text());registered={}
    refs=json.loads((REPAIR/'FINAL_REVIEW.json').read_text())['immutable_references_preserved']
    assert all(refs.values())
    #The actual frozen A plus local task/direction/event heads, not the old
    #presentation connected120 policy. The base ONNX is explicitly only A.
    sources=[('A weights','동결 A 정책',RESEARCH/'logs/repeatable_unit_terrain_context_fresh400_20261012/unit_context_start.pt',547,12),
        ('Task120','한 단 회복 출력',RESEARCH/'logs/support_coupling_20261029/task_pilot/update_120.pt',112,4),
        ('Direction600','보존된 방향 교정',RESEARCH/'logs/protected_single_landing_20261029/direction_fit/step_600.pt',112,4),
        ('Event80','실제 하중 사건 보정',RESEARCH/'logs/state_linked_landing_20261030/event_PPO_seed42/update_80.pt',41,3)]
    original_onnx=RESEARCH/'logs/repeatable_unit_terrain_context_fresh400_20261012/export_versioned_start/policy.onnx'
    deploy=RESEARCH/'logs/single_landing_task_20261028/h07_d40/deploy.yaml'
    scripts=['go2_front_support_repair.py','go2_front_support_bank.py','go2_front_joint_head.py',
        'go2_landing_feasibility.py','go2_protected_capture.py','go2_load_event_landing.py','run_go2_support_vertical.py']
    source_hashes={str(p):digest(p) for p in [original_onnx,deploy,*[x[2] for x in sources],REPAIR/'joint_pilot_seed42/update_20.pt',
        *[RESEARCH/'scripts/analysis'/f for f in scripts]]}
    for kind in ['event80','joint20']:
        folder=CAP/kind;result=json.loads((folder/'RESULT.json').read_text());index=json.loads((folder/'videos/INDEX.json').read_text())
        bundle=DATA/'policies'/('go2-front-support-quality-'+kind+'-20261101');bundle.mkdir(exist_ok=False)
        (bundle/'exported').mkdir();shutil.copy2(original_onnx,bundle/'exported/policy.onnx')
        (bundle/'params').mkdir();shutil.copy2(deploy,bundle/'params/deploy.yaml')
        manifest={'release':NAME[kind],'policy':{'control_period_s':.02},'scope':'Base ONNX is A only; separate task/direction/event/local-joint heads form actual execution'}
        (bundle/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False))
        (bundle/'params/agent.yaml').write_text('algorithm:\n  class_name: PPO\n',encoding='utf-8')
        (bundle/'components').mkdir();stack=[]
        chosen=sources+([('Joint20','양발 이후 국소 관절 교정',REPAIR/'joint_pilot_seed42/update_20.pt',112,4)] if kind=='joint20' else [])
        for name,label,path,dim,outdim in chosen:
            target=bundle/'components'/(name.replace(' ','-')+path.suffix);shutil.copy2(path,target)
            stack.append(dict(name=name,label=label,source=str(path),copy=str(target),sha256=digest(path),input_dim=dim,output_dim=outdim))
        policy=import_bundle(store,bundle,NAME[kind],training=False)
        policy.update(algorithm='PPO',execution_stack=stack,control_dt=.02,
            stack_note='아래 ONNX 그림은 동결 A만 나타냅니다. 실제 실행은 A + 지지/스윙 규칙 + 회복 Task120 + 방향600 + 사건80'+(' + 국소4관절 PPO20' if kind=='joint20' else '')+'입니다. 발표 당시 연결 PPO120/유지보완60과 다른 버전입니다.',
            training_note='새 학습 없이 고정 체크포인트를 재실행해 기록했습니다. 영상32개는 순서 고정 진단 사례이며104/128 전체 평가와 분모를 구분합니다.',
            runtime_contract={'target':'7cm,40cm deep,1.5m wide,mu0.4; single recovery target on original two-drop map',
                'height_grid':{'shape':[21,13],'cells':273,'scale':5,'input_slice':[235,508],'source_type':'known_simulation_terrain','reference':'recorded policy input; not measured real LiDAR'},
                'policy_step_s':.02,'physics_step_s':.002,'whole_batch':128,'offset':12950000,
                'new_head_scope':'post actual bilateral latch; supported current tread; front thigh/calf only' if kind=='joint20' else None},
            provenance={'capture_plan':{'source_hashes':source_hashes,'replay_physical_error':result['physical_state_error'],
                'replay_action_error':result['applied_action_error'],'original_labels_exact':result['all_original_labels_exact']},
                'quality_report':str(CAP/'QUALITY_REVIEW.json')})
        store.save_policy(policy);pid=policy['id']
        session=DATA/'sessions'/('front-support-quality-'+kind+'-20261101');session.mkdir(exist_ok=False)
        robot=session/'robot';robot.mkdir();shutil.copy2('/home/hyeon/unitree_ros/robots/go2_description/urdf/go2_description.urdf',robot/'go2.urdf')
        shutil.copytree('/home/hyeon/unitree_ros/robots/go2_description/dae',robot/'dae')
        specs={};media=[];events=[];episode_info={};columns=[];all_rows=[];state_arrays=[];step_arrays=[];time_arrays=[]
        z=np.load(folder/'CAPTURE.npz');sall,mall=z['states'],z['mechanical'];obs=z['observations_first32'];acts=z['actions']
        oldacts=z['same_input_original_action_first32'];gates=z['joint_gate_first32'];oldg=z['old_gate_first32'];deltas=z['joint_delta_first32']
        def add(name,label,unit='',category='몸 상태',**extra):
            columns.append(name);specs[name]=dict(display_name=label,unit=unit,category=category,**extra)
        add('time_s','실제 물리 시각','s','시간')
        for ax in 'xyz':add('base/'+ax,'몸체 위치 '+ax,'m',frame_id='world');add('base/v'+ax,'몸체 속도 '+ax,'m/s',frame_id='world');add('base/w'+ax,'몸체 각속도 '+ax,'rad/s',frame_id='world')
        for ax in 'xyzw':add('base/q'+ax,'몸체 quaternion '+ax)
        for quantity,label,unit in [('position','실제 관절 각도','rad'),('velocity','실제 관절 속도','rad/s'),('target','직전 구간 적용 목표','rad'),('error','직전 목표 − 실제 각도','rad')]:
            for j in JOINTS:add('joint/'+j+'/'+quantity,label+' · '+j,unit,'관절',joint=j,quantity=quantity)
        for leg in ['FL','FR']:
            add('load/'+leg+'_vertical','실제 수직 하중 '+leg,'N','접촉');add('load/'+leg+'_BW','체중 대비 하중 '+leg,'BW','접촉')
            for ax in 'xyz':add('foot/'+leg+'/'+ax,'발 위치 '+leg+' '+ax,'m','접촉',frame_id='world')
        for key,label,unit in [('gx','핸드스탠드 자세 축',''),('yaw_deg','방향 오차','deg'),('rear_BW','뒷발 하중 합','BW'),('body_speed','몸체 수평속도','m/s'),('native_mode','원래 제어기 단계',''),('new_gate','새 관절 교정 활성','bool'),('old_gate','기존 회복 출력 활성','bool'),('recovery_done','900ms 회복 완료','bool')]:add('quality/'+key,label,unit,'회복 검증')
        for j in range(12):add(f'action/applied/{j:02d}',f'실제 다음 구간 최종 명령 [{j}]','','정책 출력');add(f'action/frozen_same_input/{j:02d}',f'같은 입력 기존 명령 [{j}]','','정책 출력')
        for j in range(547):add(f'policy_input/{j:03d}',f'실제 정책 입력 [{j}]','','관측 입력',description='이 명령을 계산할 때 실제 소비한547차원 입력. 미수집 시 null.')
        for rec in index['records']:
            case=rec['case'];v=rec['media']
            if not v:continue
            first,last=rec['source_start_step'],rec['source_end_step'];steps=np.arange(first,last+1)
            s,m=sall[steps,case],mall[steps,case];raw=result['raw_rows'][case];label=result['rows'][case]
            episode_info[str(case)]={'case':case,'outcome':label,'path':raw,'quality':quality['models'][kind]['rows'][case]}
            a={};a['time_s']=s[:,40]
            for j,ax in enumerate('xyz'):a['base/'+ax]=m[:,j];a['base/v'+ax]=m[:,7+j];a['base/w'+ax]=m[:,10+j]
            for j,ax in enumerate('xyzw'):a['base/q'+ax]=m[:,[4,5,6,3][j]]
            for j,name in enumerate(JOINTS):
                for q,x in [('position',m[:,13+j]),('velocity',m[:,25+j]),('target',m[:,52+j]),('error',m[:,52+j]-m[:,13+j])]:a['joint/'+name+'/'+q]=x
            for foot,leg in enumerate(['FL','FR']):
                a['load/'+leg+'_vertical']=s[:,41+foot];a['load/'+leg+'_BW']=s[:,41+foot]/s[:,39]
                for j,ax in enumerate('xyz'):a['foot/'+leg+'/'+ax]=m[:,(49 if foot==0 else 46)+j]
            def recorded(array):
                out=np.full((len(steps),)+array.shape[2:],np.nan);valid=steps<len(array);out[valid]=array[steps[valid],case];return out
            next_actions=recorded(acts);before_actions=recorded(oldacts);inp=recorded(obs)
            a.update({'quality/gx':s[:,10],'quality/yaw_deg':np.rad2deg(s[:,7]),'quality/rear_BW':s[:,30:32].sum(1)/s[:,39],
                'quality/body_speed':np.linalg.norm(s[:,94:96],axis=1),'quality/native_mode':s[:,0],
                'quality/new_gate':recorded(gates),'quality/old_gate':recorded(oldg),
                'quality/recovery_done':np.zeros(len(steps)) if label['body_complete_time'] is None else (s[:,40]>=label['body_complete_time']).astype(float)})
            for j in range(12):a[f'action/applied/{j:02d}']=next_actions[:,j];a[f'action/frozen_same_input/{j:02d}']=before_actions[:,j]
            for j in range(547):a[f'policy_input/{j:03d}']=inp[:,j]
            all_rows.extend([[0,case,int(step),*[float(a[k][r]) for k in columns]] for r,step in enumerate(steps)])
            for name,when in [('첫발 하단 지지',rec['first_contact_time']),('양발 하단 지지',raw['pair_time']),('900ms 자세 회복(연속지지 별도)',label['body_complete_time']),('앞발 지지 이탈',label['front_break_time'])]:
                if when is None:continue
                k=int(np.argmin(abs(s[:,40]-when)))
                if abs(s[k,40]-when)<.021:events.append(dict(env='0',episode=str(case),step=int(steps[k]),label=name,origin='physical_record_readout'))
            target=session/f'case{case:02d}_1x.mp4';shutil.copy2(folder/'videos'/v['path'],target)
            media.append({**v,'path':target.name,'env':'0','episode':str(case)})
            state_arrays.append(m);step_arrays.append(steps);time_arrays.append(s[:,40])
        with (session/'trace.csv').open('w',newline='') as f:
            writer=csv.writer(f);writer.writerow(['env_id','episode_id','step',*columns]);writer.writerows(all_rows)
        scene_boxes=[]
        import xml.etree.ElementTree as ET
        for geom in ET.parse(RESEARCH/'logs/single_landing_task_20261028/h07_d40/scene.xml').findall('worldbody/geom'):
            if geom.get('type')=='box':scene_boxes.append(dict(name=geom.get('name','tread'),center=list(map(float,geom.get('pos','0 0 0').split())),half_size=list(map(float,geom.get('size').split())),color=[202,214,208]))
        metadata=dict(name='순서 고정32개 · 성공·실패 모두 포함' if kind=='joint20' else '동일 시작 비교 · 기존80 첫8개',
            context='실제7cm/40cm/마찰.4의 같은 전체시작128 평가에서 순서로 고정한 사례입니다. 이 실행 목록의 비율을81%로 해석하지 않습니다.',
            conditions={'height_cm':7,'landing_depth_cm':40,'lateral_width_m':1.5,'friction':.4,'offset':12950000,'batch':128},
            outcome_scope='81.3%는 전체128에서104회 실제 순차디딤과 앞발 지지900ms회복. 영상은 정지 후 다음 발/무미끄럼/부드러운 착지까지 보장하지 않습니다.',
            episode_assessments=episode_info,default_step=media[0]['source_steps'][0],
            state_timing='same pre-command state; current action drives following20ms; mechanical target is previous interval',
            time_alignment='recorded_step',missing=['실행 보상','실물 센서','Isaac 영상','실제 구동 토크'],
            validation_notes=['첫발→반대발 약.39초; 첫발하중은유지하나몸은이동','미세접촉이동은0이아님','첫발완전안정후둘째발이라는주장은미확인'])
        doc=dict(schema_version=1,policy_id=pid,model_sha256=policy['model_source']['sha256'],execution_identity=execution_identity(policy),trace='trace.csv',signal_specs=specs,metadata=metadata,
            media=media,events=events,robot={'urdf':'robot/go2.urdf','packages':{'go2_description':'.'},'label':'같은 실제 물리기록 Go2',
                'joints':[{'name':j,**{q:f'joint/{j}/{q}' for q in ['position','velocity','target','error']}} for j in JOINTS],
                'base_pose':{'position':['base/x','base/y','base/z'],'quaternion_xyzw':['base/qx','base/qy','base/qz','base/qw']},'scene_boxes':scene_boxes})
        (session/'session.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2));run=import_session(store,session)
        for path,label in [(CAP/'QUALITY_REVIEW.json','전체128 디딤·미끄럼 품질 검증'),(folder/'RESULT.json','원평가 일치와 전체128 판정'),(folder/'videos/INDEX.json','순서고정32개 영상 목록')]:
            entry=store.register_file(pid,path);run.setdefault('metadata',{}).setdefault('artifacts',[]).append(dict(label=label,file_id=entry['id']))
        store.save_run(run);policy['preferred_run_id']=run['id'];store.save_policy(policy)
        store.save_evaluation(pid,folder/'RESULT.json',dict(name='원판정 보존 · 전체시작128',seed=12950000,seed_role='evaluation_start_offset_not_learning_seed',
            metrics={'앞발 지지 회복 (%)':result['counts']['front_recovery']/128*100,'순차 디딤 경로 (%)':result['counts']['support_path']/128*100,
                '방향까지 회복 (%)':result['counts']['front_heading']/128*100,'실제 평가 횟수':128},
            protocol={'task':'7cm single-tread recovery','envs':128,'condition_key':kind+'-mu04-h07-d40',
                'condition_label':'7cm/40cm/μ0.4 · 128개 동일 시작','checkpoint':str(chosen[-1][2]),'full_start':True,'replayed_physics_error':0}))
        registered[kind]=dict(policy_id=pid,run_id=run['id'],episodes=len(episode_info),videos=len(media),session=str(session))
        print('FRONT_SUPPORT_REGISTERED',kind,registered[kind],flush=True)
    pid=registered['joint20']['policy_id'];rid=registered['joint20']['run_id']
    figures=[]
    for title,counts_,definition in [('앞발 지지 회복 · 동일128회',[80,104],'한발씩 실제 지지경로 +900ms회복,그전에40ms지지이탈/뒷발재지지없음'),
        ('회복 후0.5초 유지 · 동일128회',[57,87],'앞발지지회복을완료한뒤추가.5초같은단에서앞발지지유지')]:
        figures.append(create_figure(store,pid,dict(title=title,kind='success_rate',condition='MuJoCo · 7cm / 40cm / μ0.4 · offset12950000',
            source_note=str(REPAIR/'FINAL_REVIEW.json'),success_definition=definition,caption='후보고정후새128짝비교.영상32개비율과다릅니다.자연스러움/느린하강/실기성공률이아닙니다.',
            groups=[dict(label=k,successes=n,trials=128) for k,n in zip(['기존 PPO80','관절 보완20'],counts_)]),[DATA,RESEARCH]))
    state=apply_action(store,dict(op='add_folder',name='7cm 한 단 · 앞발 지지 검증 (11/01)'));parent=state['last_created_id']
    pageids=[]
    for name,policy_id,run_id,episode,view in [
        ('관절 보완20 · 순서 고정32개',pid,rid,'0','signals'),
        ('성공 예시 · case01',pid,rid,'1','signals'),
        ('회복 미충족 · case18',pid,rid,'18','signals'),
        ('경로 기준 미충족 · case25',pid,rid,'25','signals'),
        ('전체128 · 비교 그래프',pid,None,None,'figures'),
        ('기존80 · 동일 시작 비교',registered['event80']['policy_id'],registered['event80']['run_id'],'1','signals')]:
        target={'policy_id':policy_id,'view':view}
        if run_id:target.update(run_id=run_id,env='0',episode=episode,state={'replayOpen':True})
        tree=apply_action(store,dict(op='add_page',name=name,parent_id=parent,target=target));pageids.append(dict(name=name,page_id=tree['last_created_id']))
    after=snapshot(DATA/'catalog.sqlite3');differences={}
    for table,rows in before.items():
        if table=='workspace_tree':continue
        now={r[0]:r for r in after[table]}
        missing=[r[0] for r in rows if r[0] not in now or now[r[0]]!=r]
        if missing:differences[table]=missing
    assert not differences,differences
    oldtree=json.loads(before['workspace_tree'][0][1]);newtree=json.loads(after['workspace_tree'][0][1]);oldnodes={n['id']:n for n in oldtree['nodes']};newnodes={n['id']:n for n in newtree['nodes']}
    assert all(newnodes.get(k)==v for k,v in oldnodes.items())
    assert all(digest(Path(p))==h for p,h in source_hashes.items())
    final=dict(registered=registered,pages=pageids,figures=[f['id'] for f in figures],old_rows_and_nodes_preserved=True,original_sources_preserved=True,
        URL=f'http://127.0.0.1:8765/?page={pageids[0]["page_id"]}',source_plan=str(RESEARCH/'experiments/go2_handstand/2026-11-01_joint20_visual_dashboard_plan.md'))
    (ART/'REGISTERED.json').write_text(json.dumps(final,ensure_ascii=False,indent=2));print('FRONT_SUPPORT_DASHBOARD',json.dumps(final,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
