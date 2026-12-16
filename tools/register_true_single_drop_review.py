"""Correct our reviewed entry to one physical drop; preserve all old files."""
import copy,csv,json,shutil,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,DATA,digest
from backend.importer import import_bundle
from backend.sessions import import_session
from backend.identity import execution_identity

ROOT=Path(__file__).resolve().parents[1];R=Path('/home/hyeon/HandStand/logs/true_single_drop_review_20261101')
ART=ROOT/'artifacts/true-single-drop-review-20261101';OLDPID='c5b79c512eadb0d3988b'
PAGES=['42eb65aab07d4565aa75','774793757f8f4dca9532']
JOINTS=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]


def main():
    ART.mkdir(exist_ok=False);store=Store();parent=store.policy(OLDPID);oldruns=store.runs(OLDPID)
    with store.connect() as c:
        archive={table:[dict(r) for r in c.execute(f'SELECT * FROM "{table}"')] for table in ['policies','runs','evaluations','workspace_tree','figures']}
    (ART/'CATALOG_BEFORE.json').write_text(json.dumps(archive,ensure_ascii=False,indent=2))
    summary=json.loads((R/'SUMMARY.json').read_text());contract=json.loads((R/'map/CONTRACT.json').read_text())
    assert summary['summary']['n']==256 and contract['one_physical_drop']
    bundle=DATA/'policies/go2-joint20-true-single-drop-20261101';bundle.mkdir(exist_ok=False)
    for name in ['exported','params','components']:(bundle/name).mkdir()
    shutil.copy2(parent['model_source']['path'],bundle/'exported/policy.onnx')
    shutil.copy2(R/'map/deploy.yaml',bundle/'params/deploy.yaml')
    (bundle/'manifest.json').write_text(json.dumps({'release':'단일7cm · joint20 실제지지 검증','scope':'same weights, corrected one-drop terrain and inputs; not a new trained improvement'},ensure_ascii=False))
    (bundle/'params/agent.yaml').write_text('algorithm:\n  class_name: PPO\n')
    stack=copy.deepcopy(parent['execution_stack'])
    for entry in stack:
        source=Path(entry['copy']);dest=bundle/'components'/source.name;shutil.copy2(source,dest);assert digest(dest)==entry['sha256'];entry['copy']=str(dest)
    policy=import_bundle(store,bundle,'Go2 · 단일7cm · 관절PPO20 검증(미완성)',training=False)
    policy.update(algorithm='PPO',execution_stack=stack,control_dt=.02,
        stack_note='기존joint20 가중치 그대로. A·지지 규칙·회복120·방향600·사건80·국소관절20 전체 실행. 아래 ONNX는 동결A 부분만입니다.',
        training_note='이번 추가학습 없음. 실제 한 단 맵과 지형 입력을 맞춰256개 전체시작 재평가. 기존두단81.3%를 재사용하지 않음.',
        runtime_contract={'target':'one physical7cm drop; mu0.4; lower floor remains flat','physical_steps':1,
            'virtual_recovery_region_x':[.5,.9],'landing_floor_z':-.07,'policy_step_s':.02,'physics_step_s':.002,
            'native_evaluation_starts':256,'offsets':[12950000,12960000],'normal_GUI_DDS_rate_not_measured_here':True},
        provenance={'capture_plan':{'source_hashes':contract['source_hashes'],'one_drop_map_contract':contract,
            'summary':str(R/'SUMMARY.json'),'plan':'/home/hyeon/HandStand/experiments/go2_handstand/2026-11-01_true_single_drop_review_plan.md'}})
    store.save_policy(policy);pid=policy['id']
    source_doc=json.loads((Path(oldruns[0]['session_root'])/'session.json').read_text());kept=[]
    for label,case,name in [('success',77,'성공 예시 · 순차 디딤·교정 회복·전체 후속 관찰'),('failure',115,'실패 예시 · 착지 뒤 자세 붕괴·낙상')]:
        folder=R/'videos'/f'{label}_12950000_{case}';index=json.loads((folder/'INDEX.json').read_text());row=index['row']
        root=DATA/'sessions'/f'true-single-drop-joint20-{label}-20261101';root.mkdir(exist_ok=False)
        shutil.copytree(Path(oldruns[0]['session_root'])/'robot',root/'robot');shutil.copy2(folder/index['media']['path'],root/index['media']['path'])
        z=np.load(R/'fixed_12950000/CAPTURE.npz');s=z['states'][:,case];m=z['mechanical'][:,case];a=z['actions'][:,case];gate=z['joint_gates'][:,case]
        steps=np.arange(index['first_step'],index['last_step']+1);data={'time_s':s[:,40]}
        for j,ax in enumerate('xyz'):data['base/'+ax]=m[:,j];data['base/v'+ax]=m[:,7+j];data['base/w'+ax]=m[:,10+j]
        for j,ax in enumerate('xyzw'):data['base/q'+ax]=m[:,[4,5,6,3][j]]
        for j,joint in enumerate(JOINTS):
            for q,values in [('position',m[:,13+j]),('velocity',m[:,25+j]),('target',m[:,52+j]),('error',m[:,52+j]-m[:,13+j])]:data['joint/'+joint+'/'+q]=values
        for foot,leg in enumerate(['FL','FR']):
            data['load/'+leg+'_vertical']=s[:,41+foot];data['load/'+leg+'_BW']=s[:,41+foot]/s[:,39]
            for j,ax in enumerate('xyz'):data['foot/'+leg+'/'+ax]=m[:,(49 if foot==0 else 46)+j]
        complete=row['recovery_complete_time']
        data.update({'quality/gx':s[:,10],'quality/yaw_deg':np.rad2deg(s[:,7]),'quality/rear_BW':s[:,30:32].sum(1)/s[:,39],
            'quality/body_speed':np.linalg.norm(s[:,94:96],axis=1),'quality/native_mode':s[:,0],
            'quality/new_gate':np.r_[gate,np.nan],'quality/recovery_done':np.zeros(len(s)) if complete is None else (s[:,40]>=complete).astype(float)})
        for j in range(12):data[f'action/applied/{j:02d}']=np.r_[a[:,j],np.nan]
        specs={k:source_doc['signal_specs'][k] for k in data}
        with (root/'trace.csv').open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['env_id','episode_id','step',*data])
            for k in steps:w.writerow([0,case,int(k),*[float(v[k]) for v in data.values()]])
        events=[]
        for title,stamp in [('첫발 하단 지지',row['first_lower_time']),('양발 하단 지지',row['pair_time']),('단 안900ms 회복 확인',complete),('자세·지지 이탈',row['first_full_horizon_posture_or_rear_loss'])]:
            if stamp is not None:
                k=int(np.argmin(abs(s[:,40]-stamp)));events.append(dict(env='0',episode=str(case),step=k,label=title,origin='actual_one_drop_trajectory'))
        metadata={'name':name,'default_step':int(steps[0]),
            'context':'실제 한 단:0→-7cm,이후 평지. 같은joint20정책,마찰.4.40cm는 회복 평가구역이며 다음 낙차가 아닙니다.',
            'display_note':'새 전체시작256회:순차도착251,지지한 스윙경로102,단 안900ms회복52,추가3초지지43.미끄럼>.10m/s가60ms지속하는 조건까지 제외하면13회입니다.81.3%는 다른 두단맵의 이전 지표라 이 조건에 적용하지 않습니다.',
            'outcome_label':name,'outcome':{'first_tread_success':label=='success','assessment':row},
            'outcome_scope':'선택한 예시이지 성공률의 분모가 아닙니다.실제25초까지 관찰했으며 성공 순간에 자르거나 마지막프레임을 반복하지 않았습니다.미끄럼 문턱은 검증용 운영 정의이며 인간의 자연스러움 정답라벨이 아닙니다.별도 GUI/DDS 성공률과 구분합니다.',
            'episode_assessments':{str(case):row},'conditions':{'height_cm':7,'physical_drops':1,'recovery_region_cm':40,'friction':.4,'offset':12950000},
            'paired_playback':{'start_step':int(steps[0]),'end_step':int(steps[-1]),'start_time_s':float(s[steps[0],40]),'end_time_s':float(s[steps[-1],40]),'rows':len(steps)},
            'state_timing':'same pre-command state; action drives following20ms; target is previous interval',
            'missing':['정책 입력전체','실물 신호','정확한 실기토크'],'overall_summary':summary['summary']}
        robot=copy.deepcopy(source_doc['robot']);robot['scene_boxes']=[
            {'name':'upper_tread','center':[-1.75,0,-.1],'half_size':[2.25,.75,.1],'color':[210,220,228]},
            {'name':'lower_flat_display','center':[2,0,-.075],'half_size':[6,4,.005],'color':[220,237,224]}]
        doc={'schema_version':1,'policy_id':pid,'model_sha256':policy['model_source']['sha256'],'execution_identity':execution_identity(policy),
            'trace':'trace.csv','signal_specs':specs,'metadata':metadata,'media':[index['media']],'events':events,'robot':robot}
        (root/'session.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2));run=import_session(store,root);assert len(run['media'])==len(run['episodes'])==1
        kept.append({'label':label,'run_id':run['id'],'case':case,'page_id':PAGES[len(kept)],'name':name,'first_step':int(steps[0])})
    counts=summary['summary']['counts'];store.save_evaluation(pid,R/'SUMMARY.json',{'name':'실제한단 · 전체시작256 · 단계별 판정',
        'metrics':{'전체시작 횟수':256,'양발 순차도착 (%)':counts['sequential_loaded_pair']/256*100,
            '지지한 순차스윙 경로 (%)':counts['clean_supported_path']/256*100,'단 안900ms회복 (%)':counts['recovery900ms']/256*100,
            '회복+3초지지 (%)':counts['support_preserved_extra3s']/256*100,'지속미끄럼 검사까지 통과 (%)':counts['proper_motion_success']/256*100},
        'protocol':{'physical_drops':1,'height_cm':7,'virtual_recovery_region_cm':40,'full_start':True,'native_not_DDS':True,
            'no_yaw_angle_cap':True,'criterion_source':str(R/'SUMMARY.json')}})
    policy['preferred_run_id']=kept[0]['run_id'];store.save_policy(policy)
    with store.lock,store.connect() as c:
        c.execute('BEGIN IMMEDIATE');tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0])
        for item in kept:
            node=next(n for n in tree['nodes'] if n['id']==item['page_id']);node.update(name=item['name'],target={'policy_id':pid,'view':'signals','run_id':item['run_id'],'env':'0','episode':str(item['case']),'step':item['first_step'],'state':{'replayOpen':True}})
        folder=next(n for n in tree['nodes'] if n['id']==next(n for n in tree['nodes'] if n['id']==PAGES[0])['parent_id']);folder['name']='실제 한 단7cm · 성공 / 실패 검증'
        tree['nodes']=[n for n in tree['nodes'] if n['id']!='policy-'+OLDPID];tree['known_policy_ids']=[x for x in tree['known_policy_ids'] if x!=OLDPID];tree['revision']+=1
        c.execute('UPDATE workspace_tree SET document=? WHERE id=1',(json.dumps(tree,ensure_ascii=False),))
        # Archive only our superseded two-drop catalogue documents; never delete files.
        c.execute('DELETE FROM runs WHERE policy_id=?',(OLDPID,));c.execute('DELETE FROM evaluations WHERE policy_id=?',(OLDPID,));c.execute('DELETE FROM policies WHERE id=?',(OLDPID,))
    assert len(store.runs(pid))==2
    with store.connect() as c:
        for table in ['policies','runs','evaluations']:
            now={r['id']:dict(r) for r in c.execute(f'SELECT * FROM "{table}"')}
            for row in archive[table]:
                if (row['id']==OLDPID if table=='policies' else row['policy_id']==OLDPID):continue
                assert now.get(row['id'])==row,(table,row['id'])
    result={'policy_id':pid,'runs':kept,'old_policy_catalogue_archived':OLDPID,'original_models_logs_videos_preserved':True,
        'url':f'http://127.0.0.1:8765/?policy={pid}&view=signals&page={PAGES[0]}','summary':summary['summary']}
    (ART/'RESULT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
