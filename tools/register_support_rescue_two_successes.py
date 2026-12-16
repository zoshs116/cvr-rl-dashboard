"""Append one page, one run, two episodes/videos; preserve the old catalogue."""
import copy, csv, json, shutil, sqlite3, sys
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.core import Store, DATA, digest
from backend.importer import import_bundle
from backend.sessions import import_session
from backend.identity import execution_identity
from backend.workspace_tree import get_workspace

RESEARCH=Path('/home/hyeon/HandStand/logs/joint20_support_rescue_20261102')
VIDEOS=RESEARCH/'dashboard_two_successes'
ART=ROOT/'artifacts/support-rescue-two-successes-20261102'
PARENT='688b41070cfbe0de7069'
JOINTS=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]


def main():
    index=json.loads((VIDEOS/'INDEX.json').read_text());assert [x['case'] for x in index['entries']]==[2,1]
    review=json.loads((RESEARCH/'FINAL_REVIEW.json').read_text());assert review['independent']['after']==122
    ART.mkdir(exist_ok=False);store=Store()
    with store.connect() as c:
        tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        archive={t:[dict(r) for r in c.execute('SELECT * FROM "'+t.replace('"','""')+'"')] for t in tables}
        with sqlite3.connect(ART/'catalog_before.sqlite3') as backup:c.backup(backup)
    (ART/'CATALOG_BEFORE.json').write_text(json.dumps(archive,ensure_ascii=False,indent=2))
    parent=store.policy(PARENT);template=store.runs(PARENT)[0]
    olddoc=json.loads((Path(template['session_root'])/'session.json').read_text())
    bundle=DATA/'policies/go2-support-rescue-calf-20261102';bundle.mkdir(exist_ok=False)
    for name in ['exported','params','components']:(bundle/name).mkdir()
    shutil.copy2(parent['model_source']['path'],bundle/'exported/policy.onnx')
    shutil.copy2(Path(parent['root'])/'params/deploy.yaml',bundle/'params/deploy.yaml')
    shutil.copy2(Path(parent['root'])/'params/agent.yaml',bundle/'params/agent.yaml')
    (bundle/'manifest.json').write_text(json.dumps(dict(release='7cm · 종아리 협응 후보 · 두 성공 기준',
        scope='unchanged joint20 + frozen observed-state calf controller; no new PPO',
        research=str(RESEARCH),original_joint20_sha=review['original_model_sha256']),ensure_ascii=False,indent=2))
    stack=copy.deepcopy(parent['execution_stack'])
    for entry in stack:
        dest=bundle/'components'/Path(entry['copy']).name
        shutil.copy2(entry['copy'],dest);assert digest(dest)==entry['sha256'];entry['copy']=str(dest)
    for source,name,label in [
        (RESEARCH/'LOCK_BEFORE_INDEPENDENT.json','CalfProposal','독립 평가 전 고정한 종아리3상태 출력'),
        (Path('/home/hyeon/HandStand/scripts/analysis/test_go2_joint20_event_rescue.py'),'ObservedOnset','실제 윗단 지지 사건으로 활성'),
        (Path('/home/hyeon/HandStand/scripts/analysis/find_go2_joint20_support_rescue.py'),'BoundedCalfOutput','첫 착지 전 종아리 차분 출력')]:
        dest=bundle/'components'/source.name;shutil.copy2(source,dest)
        stack.append(dict(name=name,label=label,source=str(source),copy=str(dest),sha256=digest(dest),learned=False))
    policy=import_bundle(store,bundle,'Go2 · 종아리 협응 후보 · 두 성공 기준',training=False)
    policy.update(algorithm='PPO + 고정 상태조건부 교정',execution_stack=stack,control_dt=.02,
        stack_note='기존joint20 전체 + 관측 가능한 윗단지지 사건에 연결한 두 종아리 교정. 새 PPO 학습이 아닙니다. ONNX 그림은 동결 A 부분만입니다.',
        training_note='원래joint20 가중치 보존. 실제 지지 구제 탐색에서 찾은 고정 후보를 독립128개 시작조건으로 확인했습니다.',
        runtime_contract={'target':'one physical 7cm drop then continuing flat floor','friction':.4,
            'physical_steps':1,'physics_step_s':.002,'policy_step_s':.02,'physical_end_s':25.,
            'independent_offset':13030000,'independent_starts':128,'new_PPO_training':False,
            'state_controller':'frozen donor30; no absolute time or case index',
            'GUI_DDS_Isaac_real_rate_not_validated':True},
        provenance={'capture_plan':{'source_hashes':{str(RESEARCH/'LOCK_BEFORE_INDEPENDENT.json'):digest(RESEARCH/'LOCK_BEFORE_INDEPENDENT.json')},
            'source_result':str(RESEARCH/'event_fullstart_donor30_13030000_n128/RESULT.json'),
            'render_index':str(VIDEOS/'INDEX.json'),'final_review':str(RESEARCH/'FINAL_REVIEW.json')}})
    store.save_policy(policy);pid=policy['id']
    root=DATA/'sessions/support-rescue-two-successes-20261102';root.mkdir(exist_ok=False)
    shutil.copytree(Path(template['session_root'])/'robot',root/'robot')
    robot=copy.deepcopy(olddoc['robot'])
    with np.load(RESEARCH/'event_fullstart_donor30_13030000_n128/CAPTURE.npz') as z:
        ss=z['states'];mm=z['mechanical'];aa=z['actions'];uu=z['requests']
    records=[];data_by_case={};media=[];events=[];assessments={}
    for entry in index['entries']:
        case=entry['case'];s=ss[:,case];m=mm[:,case];act=aa[:,case];req=uu[:,case]
        data={'time_s':s[:,40]}
        for j,ax in enumerate('xyz'):
            data['base/'+ax]=m[:,j];data['base/v'+ax]=m[:,7+j];data['base/w'+ax]=m[:,10+j]
        for j,ax in enumerate('xyzw'):data['base/q'+ax]=m[:,[4,5,6,3][j]]
        for j,joint in enumerate(JOINTS):
            for q,values in [('position',m[:,13+j]),('velocity',m[:,25+j]),('target',m[:,52+j]),('error',m[:,52+j]-m[:,13+j])]:data['joint/'+joint+'/'+q]=values
        for f,leg in enumerate(['FL','FR']):
            data['load/'+leg+'_vertical']=s[:,41+f];data['load/'+leg+'_BW']=s[:,41+f]/s[:,39]
            for j,ax in enumerate('xyz'):data['foot/'+leg+'/'+ax]=m[:,(49 if f==0 else 46)+j]
        data.update({'quality/gx':s[:,10],'quality/yaw_deg':np.rad2deg(s[:,7]),
            'quality/rear_BW':s[:,30:32].sum(1)/s[:,39],'quality/body_speed':np.linalg.norm(s[:,94:96],axis=1),
            'quality/native_mode':s[:,0],'quality/recovery_done':(s[:,40]>=entry['row']['settled_complete_time']).astype(float),
            'candidate/FR_calf_request':np.r_[req[:,2],np.nan],
            'candidate/FL_calf_request':np.r_[req[:,3],np.nan],
            'candidate/actual_request_active':np.r_[np.any(req!=0,axis=1).astype(float),np.nan],
            'example/strict_path':np.full(len(s),float(entry['kind']=='clean'))})
        for j in range(12):data[f'action/applied/{j:02d}']=np.r_[act[:,j],np.nan]
        data_by_case[case]=data
        for k in range(entry['first_step'],entry['last_step']+1):records.append((case,k))
        v=entry['media'];shutil.copy2(VIDEOS/v['path'],root/v['path']);media.append(v)
        for label,stamp in [('첫발 아래단 지지',entry['row']['entry']),('양발 아래단 지지',entry['row']['pair']),
            ('균형1초 확인',entry['row']['settled_complete_time']),
            ('추가2초 지지유지 확인',entry['row']['settled_complete_time']+2),('전체 관찰 끝',25.)]:
            events.append(dict(env='0',episode=str(case),step=int(abs(s[:,40]-stamp).argmin()),label=label,origin='recorded_same_execution'))
        if entry['recontact']:
            for label,stamp in [('첫발 모서리 재접촉',entry['recontact']['start']),('첫발 재접촉 종료',entry['recontact']['end'])]:
                events.append(dict(env='0',episode=str(case),step=int(abs(s[:,40]-stamp).argmin()),label=label,origin='physics_2ms_contact_record'))
        assessments[str(case)]=entry
    fields=list(data_by_case[2]);assert fields==list(data_by_case[1])
    specs={k:copy.deepcopy(olddoc['signal_specs'][k]) for k in fields if k in olddoc['signal_specs']}
    specs['quality/recovery_done']={'display_name':'균형1초 완료 사건 이력','description':'이후의 현재 자세를 뜻하지 않는 최초 완료 사건 이력','category':'동작 품질','unit':''}
    for key,label,unit in [('candidate/FR_calf_request','오른 앞다리 종아리 추가 요청','rad'),
            ('candidate/FL_calf_request','왼 앞다리 종아리 추가 요청','rad'),
            ('candidate/actual_request_active','새 종아리 요청 활성',''),('example/strict_path','엄격 경로 예시 여부','')]:
        specs[key]={'display_name':label,'category':'고정 교정 후보','unit':unit,'source':'same recorded candidate execution'}
    with (root/'trace.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['env_id','episode_id','step',*fields])
        for case,k in records:writer.writerow([0,case,k,*[float(data_by_case[case][field][k]) for field in fields]])
    note='같은 후보의 두 성공 예시입니다. 에피소드2=엄격한 마지막 하강 경로+회복 유지, 에피소드1=모서리 재접촉이 있지만 기능적 지지 하강+회복 유지. 실제 독립128회에서122회(95.3%)/81회(63.3%)였으며 두 영상에서 성공률을 계산하지 않습니다.'
    doc=dict(schema_version=1,policy_id=pid,model_sha256=policy['model_source']['sha256'],execution_identity=execution_identity(policy),
        trace='trace.csv',signal_specs=specs,robot=robot,media=media,events=events,
        metadata={'name':'두 성공 모습 · 2 깔끔한 경로 / 1 재접촉 후 회복','default_step':index['entries'][0]['first_step'],
            'default_episode':'2','context':note,'display_note':'환경·에피소드에서2와1을 바꿔 두 영상을 확인하세요. 각각 실제 물리11.4→25초 전체 후속관찰,1배속50fps입니다.',
            'outcome_scope':'선택 사례 두 개. 현재 고정 후보는 새 PPO 모델이 아니며, GUI/DDS·Isaac·실기 성공률이 아닙니다. 엄격 기준은 최종 공중 하강 경로까지 확인하며 모든 순간의 무미끄럼을 증명하지는 않습니다.',
            'outcome_label':'같은 후보 · 성공 기준에 따른 두 동작 품질',
            'outcome':{'first_tread_success':True,'both_examples_functional_success':True,'strict_only_episode2':True},
            'paired_playback':{'start_step':index['entries'][0]['first_step'],'end_step':index['entries'][0]['last_step'],
                'start_time_s':11.4,'end_time_s':25.,'rows':681},'episode_assessments':assessments,
            'conditions':{'height_cm':7,'physical_drops':1,'lower_floor':'continuing flat','friction':.4,'offset':13030000},
            'state_timing':'pre-command state, following20ms command; joint target measurement is previous interval',
            'recording_method':'recorded real trajectory poses rendered by existing MuJoCo offscreen renderer, no re-simulation/interpolation/padding',
            'missing':['547개 전체 정책 입력','학습 보상','실기 센서','실제 구동 토크'],
            'independent_summary':review['independent'],'artifacts':[]})
    (root/'session.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2));run=import_session(store,root)
    assert len(run['media'])==len(run['episodes'])==2
    policy['preferred_run_id']=run['id'];store.save_policy(policy)
    # Reuse the new policy's automatic page rather than creating a second page.
    tree=get_workspace(store);pageid='policy-'+pid
    with store.lock,store.connect() as c:
        c.execute('BEGIN IMMEDIATE');tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0])
        page=next(n for n in tree['nodes'] if n['id']==pageid)
        page.update(name='종아리 협응 · 두 성공 모습',parent_id='3b55aa82a70c465aade2',
            target={'policy_id':pid,'view':'signals','run_id':run['id'],'env':'0','episode':'2',
                    'step':index['entries'][0]['first_step'],'state':{'replayOpen':True}})
        tree['revision']+=1;c.execute('UPDATE workspace_tree SET document=? WHERE id=1',(json.dumps(tree,ensure_ascii=False),))
    finaltrees=json.loads(archive['workspace_tree'][0]['document'])['nodes']
    with store.connect() as c:
        for table in ['policies','runs','evaluations','figures','files']:
            if table not in archive:continue
            now={r['id']:dict(r) for r in c.execute('SELECT * FROM "'+table+'"')}
            for old in archive[table]:assert now[old['id']]==old,(table,old['id'])
        tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0])
        now={n['id']:n for n in tree['nodes']}
        for old in finaltrees:assert now[old['id']]==old,old['id']
        assert len(tree['nodes'])==len(finaltrees)+1
    result=dict(policy_id=pid,run_id=run['id'],page_id=pageid,episodes=2,videos=2,pages_added=1,
        examples=[dict(case=e['case'],title=e['title'],path=str(root/e['media']['path'])) for e in index['entries']],
        original_catalogue_rows_and_pages_unchanged=True,
        url=f'http://127.0.0.1:8765/?policy={pid}&view=signals&page={pageid}')
    (ART/'REGISTERED.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
