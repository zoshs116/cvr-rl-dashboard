"""Replace only our short success example; preserve old files and two pages."""
import copy,csv,json,shutil,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,DATA
from backend.sessions import import_session

ROOT=Path(__file__).resolve().parents[1]
RESEARCH=Path('/home/hyeon/HandStand/logs/joint20_untruncated_review_20261101')
ART=ROOT/'artifacts/front-support-quality-20261101/untruncated-success'
PID='c5b79c512eadb0d3988b';OLD='5692bcc978936911bd4a';PAGE='42eb65aab07d4565aa75'
JOINTS=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]


def main():
    ART.mkdir(exist_ok=False);store=Store();prior=store.run(OLD)
    with store.connect() as c:
        archive={table:[dict(r) for r in c.execute(f'SELECT * FROM "{table}"')] for table in ['policies','runs','workspace_tree']}
    (ART/'CATALOG_BEFORE.json').write_text(json.dumps(archive,ensure_ascii=False,indent=2))
    index=json.loads((RESEARCH/'video_case77/INDEX.json').read_text());case=index['case'];assert case==77
    continuation=json.loads((RESEARCH/'SELECTED_CONTINUATION_AUDIT.json').read_text())['77']
    assert continuation['minimum_gx_after_entry']>.8 and continuation['maximum_rear_BW_after_entry']==0 and not continuation['fall_flag_any_after_entry']
    assert json.loads((RESEARCH/'PREFIX_AUDIT.json').read_text())['rows'][case]['exact']
    olddoc=json.loads((Path(prior['session_root'])/'session.json').read_text());doc=copy.deepcopy(olddoc)
    root=DATA/'sessions/front-support-joint20-uncut-success-20261101';root.mkdir(exist_ok=False)
    shutil.copytree(Path(prior['session_root'])/'robot',root/'robot')
    v=index['media'];shutil.copy2(RESEARCH/'video_case77'/v['path'],root/v['path'])
    z=np.load(RESEARCH/'CAPTURE.npz');s=z['states'][:,case];m=z['mechanical'][:,case];a=z['actions'][:,case];gate=z['joint_gates'][:,case]
    steps=np.arange(index['source_start_step'],index['source_end_step']+1);data={}
    data['time_s']=s[:,40]
    for j,ax in enumerate('xyz'):data['base/'+ax]=m[:,j];data['base/v'+ax]=m[:,7+j];data['base/w'+ax]=m[:,10+j]
    for j,ax in enumerate('xyzw'):data['base/q'+ax]=m[:,[4,5,6,3][j]]
    for j,name in enumerate(JOINTS):
        for q,x in [('position',m[:,13+j]),('velocity',m[:,25+j]),('target',m[:,52+j]),('error',m[:,52+j]-m[:,13+j])]:data['joint/'+name+'/'+q]=x
    for foot,leg in enumerate(['FL','FR']):
        data['load/'+leg+'_vertical']=s[:,41+foot];data['load/'+leg+'_BW']=s[:,41+foot]/s[:,39]
        for j,ax in enumerate('xyz'):data['foot/'+leg+'/'+ax]=m[:,(49 if foot==0 else 46)+j]
    complete=index['original_row']['body_complete_time']
    data.update({'quality/gx':s[:,10],'quality/yaw_deg':np.rad2deg(s[:,7]),'quality/rear_BW':s[:,30:32].sum(1)/s[:,39],
        'quality/body_speed':np.linalg.norm(s[:,94:96],axis=1),'quality/native_mode':s[:,0],
        'quality/recovery_done':(s[:,40]>=complete).astype(float),'quality/new_gate':np.r_[gate,np.nan]})
    for j in range(12):data[f'action/applied/{j:02d}']=np.r_[a[:,j],np.nan]
    specs={k:olddoc['signal_specs'][k] for k in data}
    specs['quality/recovery_done']={**specs['quality/recovery_done'],'display_name':'900ms 회복 완료 사건 이력','description':'한 번 검증된 사건의 이력입니다. 현재 단에 계속 머무른다는 뜻이 아닙니다.'}
    with (root/'trace.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['env_id','episode_id','step',*data])
        for k in steps:w.writerow([0,case,int(k),*[float(values[k]) for values in data.values()]])
    doc.update(trace='trace.csv',signal_specs=specs,media=[v],events=[])
    for label,t in [('첫발 하단 지지',index['first_contact']),('양발 하단 지지',index['pair_time']),('연속 앞발 지지·900ms 회복 확인',complete),('이전 영상 길이의 종료 지점',index['old_end_time']),('다음 바닥으로 이동 시작',index['extended']['first_postcomplete_bad_or_edge'])]:
        k=int(np.argmin(abs(s[:,40]-t)));doc['events'].append(dict(env='0',episode=str(case),step=k,label=label,origin='actual_recorded_continuation'))
    name='성공 · 순차 디딤·회복 + 이후 11초 연속 확인'
    doc['metadata'].update(name=name,default_step=int(steps[0]),
        context='동일 joint20·7cm/40cm/마찰.4·원시작case77. 회복 성공에서 중단하지 않고 물리시각25초까지 실행했습니다. 전체81.3%를 이 선택영상에서 계산하지 않습니다.',
        display_note='한 발씩 하단을 디딘 뒤 앞발 지지로 회복합니다. 회복 후 같은 단에서 약4.6초를 더 관찰하고 다음 바닥으로 이동한 뒤까지 담았습니다. 관찰 종료까지 뒷발 재지지·낙상이 없습니다. 영구 안정이나 정상 재출발의 별도 성공률을 뜻하지 않습니다.',
        outcome_label=name,outcome={'first_tread_success':True,'assessment':index['original_row'],'continuation_audit':continuation},
        outcome_scope='선택된 성공 예시 한 개입니다. 영상은 물리시각11.44→25.00초, 원속도·프레임 패딩 없음. 이전case1은 짧은 회복 판정 후의 뒷발 재접촉/자세 저하를 담지 않아 교체했습니다. 판정 기준·원평가104/128은 변경하지 않았습니다.',
        episode_assessments={str(case):{'case':case,'outcome':index['original_row'],'extended':index['extended']}},
        paired_playback={'start_step':int(steps[0]),'end_step':int(steps[-1]),'start_time_s':float(s[steps[0],40]),'end_time_s':float(s[steps[-1],40]),'rows':len(steps)},
        missing=['이번 추가구간의 정책 입력547차원','같은 입력의 기존 비교명령','실행 보상','실물 센서','실제 구동 토크'])
    (root/'session.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2));run=import_session(store,root)
    assert len(run['media'])==len(run['episodes'])==1
    with store.lock,store.connect() as c:
        c.execute('BEGIN IMMEDIATE');tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0])
        node=next(n for n in tree['nodes'] if n['id']==PAGE);assert node['target']['run_id']==OLD
        node.update(name=name,target={'policy_id':PID,'view':'signals','run_id':run['id'],'env':'0','episode':str(case),'step':int(steps[0]),'state':{'replayOpen':True}})
        tree['revision']+=1;c.execute('UPDATE workspace_tree SET document=? WHERE id=1',(json.dumps(tree,ensure_ascii=False),))
        # Only our replaced short example is unlisted; its files remain intact.
        c.execute('DELETE FROM runs WHERE id=? AND policy_id=?',(OLD,PID))
    policy=store.policy(PID);policy['preferred_run_id']=run['id'];store.save_policy(policy)
    current=store.runs(PID);assert len(current)==2 and all(len(r['media'])==1 for r in current)
    out=dict(policy_id=PID,new_run_id=run['id'],archived_old_run_id=OLD,page_id=PAGE,episodes=1,videos=1,
        actual_source_seconds=[float(s[steps[0],40]),float(s[steps[-1],40])],old_files_preserved=True,
        active_runs=[r['id'] for r in current],url=f'http://127.0.0.1:8765/?policy={PID}&view=signals&page={PAGE}')
    (ART/'RESULT.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps(out,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
