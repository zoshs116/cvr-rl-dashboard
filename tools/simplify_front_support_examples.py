"""Keep only one genuine success and one front-support failure in the dashboard.

    Prior catalogue documents are archived; no video/model/trace file is deleted.
"""
import csv,copy,json,shutil,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,DATA
from backend.sessions import import_session

ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'artifacts/front-support-quality-20261101'


def main():
    dest=ART/'simple-success-failure';dest.mkdir(exist_ok=False)
    reg=json.loads((ART/'REGISTERED.json').read_text());combined=json.loads((ART/'CONSOLIDATED.json').read_text());flag=json.loads((ART/'FLAG50_REGISTERED.json').read_text())
    store=Store();pid=reg['registered']['joint20']['policy_id'];bid=reg['registered']['event80']['policy_id']
    source=store.run(reg['registered']['joint20']['run_id']);doc=json.loads((Path(source['session_root'])/'session.json').read_text())
    with store.connect() as c:
        archive={table:[dict(r) for r in c.execute(f'SELECT * FROM "{table}"')] for table in ['policies','runs','evaluations','workspace_tree']}
    (dest/'CATALOG_BEFORE.json').write_text(json.dumps(archive,ensure_ascii=False,indent=2))
    rows=json.loads(Path('/home/hyeon/HandStand/logs/joint20_step_quality_20261101/joint20/RESULT.json').read_text())['rows']
    assert rows[1]['front_recovery'] and rows[1]['front_heading'] and rows[1]['front_break_time'] is None
    assert not rows[30]['front_recovery'] and rows[30]['support_path'] and rows[30]['front_break_time'] is not None
    kept=[]
    for slug,case,title in [('success',1,'성공 · 한 발씩 하강 → 앞발 지지 회복'),('failure',30,'실패 · 착지 후 앞발 지지 이탈')]:
        root=DATA/'sessions'/f'front-support-joint20-simple-{slug}-20261101';root.mkdir(exist_ok=False)
        video=next(v for v in doc['media'] if v['episode']==str(case));first,last=video['source_steps'][0],video['source_steps'][-1]
        count=0;times=[]
        with (Path(source['session_root'])/'trace.csv').open(newline='') as f,(root/'trace.csv').open('w',newline='') as g:
            reader=csv.DictReader(f);writer=csv.DictWriter(g,reader.fieldnames);writer.writeheader()
            for row in reader:
                if row['episode_id']==str(case) and first<=int(row['step'])<=last:writer.writerow(row);count+=1;times.append(float(row['time_s']))
        assert count and times[0]==video['frame_times'][0] and times[-1]==video['frame_times'][-1]
        shutil.copy2(Path(source['session_root'])/video['path'],root/video['path']);shutil.copytree(Path(source['session_root'])/'robot',root/'robot')
        new=copy.deepcopy(doc);new['trace']='trace.csv';new['media']=[video]
        new['events']=[e for e in doc['events'] if e['episode']==str(case) and first<=e['step']<=last]
        new['metadata']={**doc['metadata'],'name':title,'default_step':first,
            'context':f'동일 관절 PPO20·7cm/40cm/마찰.4의 대표 {slug} 사례(case{case}). 전체 성공률은 원평가104/128이며 이 두 영상으로 계산하지 않습니다.',
            'display_note':('한 발씩 하중을 받으며 내려온 뒤 뒷발을 다시 딛지 않고 앞발 지지로 회복한 사례입니다.' if slug=='success' else '순차 착지는 했지만 이후 앞발 지지가 끊겨 회복에 실패한 사례입니다. 몸통 낙상 판정과는 구분합니다.'),
            'outcome_label':title,'outcome':{'first_tread_success':slug=='success','assessment':rows[case]},
            'outcome_scope':'선택한 동작 예시입니다. 영상 두 개의 비율을 전체 성공률로 해석하지 않습니다.',
            'episode_assessments':{str(case):doc['metadata']['episode_assessments'][str(case)]},
            'paired_playback':{'start_step':first,'end_step':last,'start_time_s':times[0],'end_time_s':times[-1],'rows':count}}
        (root/'session.json').write_text(json.dumps(new,ensure_ascii=False,indent=2));run=import_session(store,root)
        assert len(run['episodes'])==len(run['media'])==1
        kept.append({'slug':slug,'case':case,'run_id':run['id'],'name':title,'first_step':first,'media':1,'rows':count})
    obsolete=[source['id'],combined['run_id'],flag['run_id']]
    success_page=next(p['page_id'] for p in reg['pages'] if p['name']=='성공 예시 · case01')
    failure_page=next(p['page_id'] for p in reg['pages'] if p['name']=='회복 미충족 · case18')
    old_pageids={p['page_id'] for p in reg['pages']}|{flag['page_id'],combined['page_id']}
    with store.lock,store.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0]);nodes=tree['nodes']
        detail=next(n for n in nodes if n['name']=='개별 시도·비교 상세(원본 보존)' and n['kind']=='folder');parent=detail['parent_id']
        remove=(old_pageids-{success_page,failure_page})|{detail['id'],'policy-'+bid}
        tree['nodes']=[n for n in nodes if n['id'] not in remove]
        for page_id,item in zip([success_page,failure_page],kept):
            node=next(n for n in tree['nodes'] if n['id']==page_id);node.update(name=item['name'],parent_id=parent,
                target={'policy_id':pid,'view':'signals','run_id':item['run_id'],'env':'0','episode':str(item['case']),'step':item['first_step'],'state':{'replayOpen':True}})
            item['page_id']=page_id
        next(n for n in tree['nodes'] if n['id']==parent)['name']='7cm 한 단 · 성공 / 실패'
        tree['revision']+=1;c.execute('UPDATE workspace_tree SET document=? WHERE id=1',(json.dumps(tree,ensure_ascii=False),))
        for rid in obsolete:c.execute('DELETE FROM runs WHERE id=? AND policy_id=?',(rid,pid))
        c.execute('DELETE FROM runs WHERE policy_id=?',(bid,));c.execute('DELETE FROM evaluations WHERE policy_id=?',(bid,));c.execute('DELETE FROM policies WHERE id=?',(bid,))
        tree['known_policy_ids']=[x for x in tree['known_policy_ids'] if x!=bid]
        c.execute('UPDATE workspace_tree SET document=? WHERE id=1',(json.dumps(tree,ensure_ascii=False),))
    policy=store.policy(pid);policy['preferred_run_id']=kept[0]['run_id'];store.save_policy(policy)
    assert {r['id'] for r in store.runs(pid)}=={x['run_id'] for x in kept}
    out={'policy_id':pid,'runs':kept,'archive':str(dest/'CATALOG_BEFORE.json'),'original_videos_models_traces_preserved':True,
        'archived_visible_runs':obsolete,'removed_comparison_policy_from_catalog':bid,
        'url':f'http://127.0.0.1:8765/?policy={pid}&view=signals&page={success_page}'}
    (dest/'RESULT.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps(out,ensure_ascii=False))


if __name__=='__main__':main()
