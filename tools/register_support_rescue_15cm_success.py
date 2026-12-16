"""Append one15cm condition/page/run/video; preserve existing catalogue."""
import copy,csv,json,shutil,sqlite3,sys
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.core import Store,DATA,digest
from backend.importer import import_bundle
from backend.sessions import import_session
from backend.identity import execution_identity
from backend.workspace_tree import get_workspace

SOURCE=Path('/home/hyeon/HandStand/logs/support_rescue_height11_15_20261102/single15')
VIDEOS=SOURCE/'dashboard_strict_success'
ART=ROOT/'artifacts/support-rescue-15cm-success-20261102'
PARENT='6edf97d26ede997be6e5'
JOINTS=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]


def main():
    entry=json.loads((VIDEOS/'INDEX.json').read_text());case=entry['case'];assert case==8
    raw=json.loads((SOURCE/'RESULT.json').read_text());assert entry['row']==raw['rows'][case]
    assert entry['row']['metrics']['settled_clean_then2s'] and entry['row']['whole_horizon_break'] is None
    ART.mkdir(exist_ok=False);store=Store()
    with store.connect() as c:
        tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        archive={t:[dict(r) for r in c.execute('SELECT * FROM "'+t.replace('"','""')+'"')] for t in tables}
        with sqlite3.connect(ART/'catalog_before.sqlite3') as backup:c.backup(backup)
    (ART/'CATALOG_BEFORE.json').write_text(json.dumps(archive,ensure_ascii=False,indent=2))
    parent=store.policy(PARENT);template=store.runs(PARENT)[0]
    olddoc=json.loads((Path(template['session_root'])/'session.json').read_text())
    bundle=DATA/'policies/go2-support-rescue-15cm-20261102';bundle.mkdir(exist_ok=False)
    for name in ['exported','params','components']:(bundle/name).mkdir()
    shutil.copy2(parent['model_source']['path'],bundle/'exported/policy.onnx')
    shutil.copy2(raw['geometry']['deploy'],bundle/'params/deploy.yaml')
    shutil.copy2(Path(parent['root'])/'params/agent.yaml',bundle/'params/agent.yaml')
    (bundle/'manifest.json').write_text(json.dumps(dict(release='15cm 제로샷 · 엄격 경로 선택 사례',
        scope='same frozen joint20+donor30 policy; actual15cm map/deploy condition, not new learning',
        source_result=str(SOURCE/'RESULT.json'),selected_case=case),ensure_ascii=False,indent=2))
    stack=copy.deepcopy(parent['execution_stack'])
    for component in stack:
        target=bundle/'components'/Path(component['copy']).name
        shutil.copy2(component['copy'],target);assert digest(target)==component['sha256'];component['copy']=str(target)
    policy=import_bundle(store,bundle,'Go2 · 15cm 제로샷 · 엄격 경로 선택 사례',training=False)
    assert policy['model_source']['sha256']==parent['model_source']['sha256']
    policy.update(algorithm=parent['algorithm'],execution_stack=stack,control_dt=.02,
        stack_note='7cm 후보와 동일한 전체 가중치·고정 종아리 출력. ONNX 그림은 동결 A 부분만입니다. 실제15cm 맵/배포 조건의 평가용 레코드이며 새 학습 정책이 아닙니다.',
        training_note='추가 학습 없음. 기존 Python7cm 기하 가정도 그대로 남긴15cm 제로샷입니다.',
        runtime_contract={**parent['runtime_contract'],'target':'one physical15cm drop then continuing flat floor',
            'height_m':.15,'physical_steps':1,'new_PPO_training':False,
            'Python_geometry_constants':'unchanged7cm/40cm assumptions','selected_video_case':case},
        provenance={'capture_plan':{'source_hashes':{
            str(SOURCE/'RESULT.json'):digest(SOURCE/'RESULT.json'),
            raw['geometry']['scene']:digest(Path(raw['geometry']['scene'])),
            raw['geometry']['deploy']:digest(Path(raw['geometry']['deploy']))},
            'source_result':str(SOURCE/'RESULT.json'),'render_index':str(VIDEOS/'INDEX.json')},
            'same_weights_as_policy':PARENT,'condition_only_not_new_training':True})
    store.save_policy(policy);pid=policy['id']
    root=DATA/'sessions/support-rescue-15cm-success-20261102';root.mkdir(exist_ok=False)
    shutil.copytree(Path(template['session_root'])/'robot',root/'robot')
    robot=copy.deepcopy(olddoc['robot'])
    for box in robot['scene_boxes']:
        if box['name']=='lower_flat_display':box['center'][2]=-.155
    with np.load(SOURCE/'CAPTURE.npz') as z:
        s=z['states'][:,case];m=z['mechanical'][:,case];act=z['actions'][:,case];req=z['requests'][:,case]
    data={'time_s':s[:,40]}
    for j,axis in enumerate('xyz'):
        data['base/'+axis]=m[:,j];data['base/v'+axis]=m[:,7+j];data['base/w'+axis]=m[:,10+j]
    for j,axis in enumerate('xyzw'):data['base/q'+axis]=m[:,[4,5,6,3][j]]
    for j,joint in enumerate(JOINTS):
        for q,values in [('position',m[:,13+j]),('velocity',m[:,25+j]),('target',m[:,52+j]),('error',m[:,52+j]-m[:,13+j])]:data['joint/'+joint+'/'+q]=values
    for f,leg in enumerate(['FL','FR']):
        data['load/'+leg+'_vertical']=s[:,41+f];data['load/'+leg+'_BW']=s[:,41+f]/s[:,39]
        for j,axis in enumerate('xyz'):data['foot/'+leg+'/'+axis]=m[:,(49 if f==0 else 46)+j]
    data.update({'quality/gx':s[:,10],'quality/yaw_deg':np.rad2deg(s[:,7]),
        'quality/rear_BW':s[:,30:32].sum(1)/s[:,39],
        'quality/body_speed':np.linalg.norm(s[:,94:96],axis=1),'quality/native_mode':s[:,0],
        'quality/recovery_done':(s[:,40]>=entry['row']['settled_complete_time']).astype(float),
        'candidate/FR_calf_request':np.r_[req[:,2],np.nan],
        'candidate/FL_calf_request':np.r_[req[:,3],np.nan],
        'candidate/actual_request_active':np.r_[np.any(req!=0,axis=1).astype(float),np.nan],
        'example/strict_path':np.ones(len(s))})
    for j in range(12):data[f'action/applied/{j:02d}']=np.r_[act[:,j],np.nan]
    specs={key:copy.deepcopy(olddoc['signal_specs'][key]) for key in data if key in olddoc['signal_specs']}
    with (root/'trace.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['env_id','episode_id','step',*data])
        for k in range(entry['first_step'],entry['last_step']+1):writer.writerow([0,case,k,*[float(data[key][k]) for key in data]])
    shutil.copy2(VIDEOS/entry['media']['path'],root/entry['media']['path'])
    events=[]
    for label,stamp in [('첫발 아래 단 접촉',entry['row']['entry']),('양발 하중40ms 확인',entry['row']['pair']),
        ('균형1초 확인',entry['row']['settled_complete_time']),('추가2초 유지 확인',entry['row']['settled_complete_time']+2),('관찰 끝',25.)]:
        events.append(dict(env='0',episode=str(case),step=int(abs(s[:,40]-stamp).argmin()),label=label,origin='same recorded execution'))
    metadata=dict(name='15cm 한 단 · 엄격 경로 선택 사례8 · 0.5배속',
        default_step=entry['first_step'],default_episode=str(case),
        context='추가학습 없는15cm 제로샷의 선택 사례1개. 전체128회 중 엄격 경로+회복 유지26회(20.3%). 이 영상이15cm의 일반적인 성공을 뜻하지 않습니다.',
        display_note='첫 하강 전부터 실제 물리25초까지 원본 자세를0.5배속으로 표시합니다. 성공 즉시 중단하지 않았습니다.',
        outcome_scope='평지 뒤 한 단의 선택 성공. 연속계단 성공·무미끄럼·작은yaw·느린하강을 보장하는 기준이 아닙니다.',
        outcome_label='15cm · 엄격 순차 경로+회복 유지 선택 성공',
        outcome={'first_tread_success':True,'strict_path':True,'whole25s_no_support_break':True},
        conditions={'height_cm':15,'physical_drops':1,'lower_floor':'continuing flat','friction':.4,'offset':13030000},
        source_result=str(SOURCE/'RESULT.json'),source_capture=str(SOURCE/'CAPTURE.npz'),
        source_scene=raw['geometry']['scene'],actual_deploy=raw['geometry']['deploy'],episode_assessments={str(case):entry['row']},
        state_timing='pre-command state, next20ms applied action; measured joint target from previous interval',
        missing=['547개 전체 입력','학습 보상','실기 센서','실제 구동 토크'])
    doc=dict(schema_version=1,policy_id=pid,model_sha256=policy['model_source']['sha256'],
        execution_identity=execution_identity(policy),trace='trace.csv',signal_specs=specs,
        robot=robot,media=[entry['media']],events=events,metadata=metadata)
    (root/'session.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2));run=import_session(store,root)
    assert len(run['media'])==len(run['episodes'])==1
    policy['preferred_run_id']=run['id'];store.save_policy(policy)
    get_workspace(store);pageid='policy-'+pid
    with store.lock,store.connect() as c:
        c.execute('BEGIN IMMEDIATE');tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0])
        page=next(node for node in tree['nodes'] if node['id']==pageid)
        page.update(name='15cm 제로샷 · 엄격 경로 성공',parent_id='3b55aa82a70c465aade2',
            target={'policy_id':pid,'view':'signals','run_id':run['id'],'env':'0','episode':str(case),
                'step':entry['first_step'],'state':{'replayOpen':True}})
        tree['revision']+=1;c.execute('UPDATE workspace_tree SET document=? WHERE id=1',(json.dumps(tree,ensure_ascii=False),))
    oldnodes=json.loads(archive['workspace_tree'][0]['document'])['nodes']
    with store.connect() as c:
        for table in ['policies','runs','evaluations','figures','files']:
            now={r['id']:dict(r) for r in c.execute('SELECT * FROM "'+table+'"')}
            for old in archive.get(table,[]):assert now[old['id']]==old,(table,old['id'])
        nowtree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0]);now={n['id']:n for n in nowtree['nodes']}
        for old in oldnodes:assert now[old['id']]==old,old['id']
        assert len(now)==len(oldnodes)+1
    result=dict(policy_id=pid,run_id=run['id'],page_id=pageid,episodes=1,videos=1,pages_added=1,
        same_weight_hashes_as_parent=True,actual15cm_deployment_identity=True,new_learning=False,
        original_catalogue_rows_and_pages_unchanged=True,
        url=f'http://127.0.0.1:8765/?policy={pid}&view=signals&page={pageid}')
    (ART/'REGISTERED.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
