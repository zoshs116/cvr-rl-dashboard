"""Correct labels only in newly-created policies/runs; verify prior catalog rows."""
import json,sys,sqlite3
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,DATA,digest
ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'artifacts/front-support-quality-20261101'
def main():
    store=Store();reg=json.loads((ART/'REGISTERED.json').read_text())
    for kind,item in reg['registered'].items():
        policy=store.policy(item['policy_id']);run=store.run(item['run_id']);count=104 if kind=='joint20' else 80
        policy['training_note']=f'새 학습 없이 고정{kind}를 재실행했습니다. 전체시작128의 앞발지지회복은{count}/128입니다. 영상 사례 수를 성공률 분모로 사용하지 않습니다.'
        store.save_policy(policy)
        text=f'{kind} 전체128에서{count}회 실제 순차디딤+앞발지지900ms회복. 영상은 첫발완전안정뒤반대발하강/무미끄럼/부드러운착지를 보장하지 않습니다.'
        run['metadata']['outcome_scope']=text
        run['metadata']['display_note']=(f'전체시작128의 앞발 지지 회복: {count}/128 ({count/128*100:.1f}%). '
            +('아래32개는순서고정영상이며성공률분모가아닙니다. ' if kind=='joint20' else '아래8개는동일시작의기존모델비교영상입니다. ')
            +'실제하중지지·순차착지후회복을검사했으며,첫발완전안정후둘째발/부드러운착지/미세미끄럼0까지보장하지않습니다.')
        for signal in run['signals']:
            if signal['name']=='quality/recovery_done':signal['display_name']='900ms 자세 회복(연속지지 판정 별도)'
        for event in run.get('named_events',[]):
            if event['label']=='900ms 앞발 지지 회복':event['label']='900ms 자세 회복(연속지지 판정 별도)'
        store.save_run(run)
        manifest=Path(item['session'])/'session.json';d=json.loads(manifest.read_text());d['metadata']['outcome_scope']=text
        d['metadata']['display_note']=run['metadata']['display_note']
        d['signal_specs']['quality/recovery_done']['display_name']='900ms 자세 회복(연속지지 판정 별도)'
        for event in d['events']:
            if event['label']=='900ms 앞발 지지 회복':event['label']='900ms 자세 회복(연속지지 판정 별도)'
        manifest.write_text(json.dumps(d,ensure_ascii=False,indent=2))
        run['session_manifest']=store.register_file(item['policy_id'],manifest);store.save_run(run)
    before=json.loads((ART/'CATALOG_BEFORE.json').read_text());c=sqlite3.connect(DATA/'catalog.sqlite3');changed={}
    for table,rows in before.items():
        if table=='workspace_tree':continue
        now={r[0]:list(r) for r in c.execute(f'SELECT * FROM "{table}"')}
        bad=[r[0] for r in rows if now.get(r[0])!=r]
        if bad:changed[table]=bad
    old=json.loads(before['workspace_tree'][0][1]);new=json.loads(c.execute('select document from workspace_tree where id=1').fetchone()[0]);newnodes={x['id']:x for x in new['nodes']}
    assert all(newnodes.get(x['id'])==x for x in old['nodes']);assert not changed,changed
    result={'old_catalog_rows_unchanged':True,'old_workspace_nodes_unchanged':True,'policy_count':c.execute('select count(*) from policies').fetchone()[0],
        'added_policies':list(reg['registered'].values()),'labels_distinguish_base_recovery_and_continuous_front_support':True}
    (ART/'FINAL_PRESERVATION.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(result)
if __name__=='__main__':main()
