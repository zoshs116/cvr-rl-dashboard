"""Revalidate current clips; optionally attach independently evidenced identity.

No raw session, model, configuration, sensor or video is overwritten.
"""
from pathlib import Path
import argparse,json
from backend.core import ROOT,Store,digest,read_config
from backend.identity import execution_identity
from backend.media_validation import validate_media


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    store=Store();plan=read_config(ROOT/'data/captures/single-drop-v11-20261028/PLAN.json')
    manifest=read_config(ROOT/'artifacts/v11-final-recordings.json');validation=read_config(ROOT/'artifacts/v11-capture-validation.json')
    policy=store.policy(manifest['policy_id']);identity=execution_identity(policy)
    changed=[p for p,h in plan['source_hashes'].items() if digest(Path(p))!=h]
    assert not changed,changed
    assert policy['config']['deployment']==read_config(Path(plan['deploy']))
    assert all(plan['source_hashes'][m['source']]==m['sha256'] for m in policy['execution_stack'])
    assert validation['status']=='passed'
    checks=[]
    for item in manifest['runs']:
        run=store.run(item['run_id']);root=Path(run['session_root'])
        assert digest(Path(run['source']['path']))==run['source']['sha256']
        assert digest(root/'rollout.npz')==run['metadata']['source_trace_sha256']
        parity=ROOT/'artifacts/v11-original-bridge-parity'/item['slug']/'PARITY.json'
        assert all(v==0 for v in read_config(parity).values())
        prior=next(r for r in validation['runs'] if r['run_id']==run['id'])
        assert prior['original_bridge_max_error']==0 and prior['rows']==run['rows']
        raw=store.table(run['id'],'0','0',[]).to_pydict();clock=list(zip(raw['_step'],raw['_time']))
        media=[validate_media(Path(m['file']['path']),m,clock) for m in run['media']]
        assert len(media)==1 and media[0]['decoded_frames']==run['rows']==len(run['sensor_frames'])
        assert [f['step'] for f in run['sensor_frames']]==raw['_step']
        assert [f['time_s'] for f in run['sensor_frames']]==raw['_time']==run['media'][0]['frame_times']
        for frame in run['sensor_frames']:assert digest(Path(frame['file']['path']))==frame['file']['sha256']
        entry={'run_id':run['id'],'slug':item['slug'],'media':media,'samples':run['rows'],'independent_parity_max':0,'sensor_files_unchanged':len(run['sensor_frames'])}
        if args.apply:
            run['execution_identity']=identity
            run['identity_validation']={'status':'historical_full_stack_verified','fingerprint':identity['fingerprint'],
                'evidence':{'capture_plan_sha256':digest(ROOT/'data/captures/single-drop-v11-20261028/PLAN.json'),
                            'parity_sha256':digest(parity),'source_files_checked':len(plan['source_hashes'])}}
            for clip,check in zip(run['media'],media):clip['validation']=check
            store.save_run(run)
        checks.append(entry)
    report={'status':'passed','applied_catalog_metadata_only':args.apply,'original_files_unchanged':len(plan['source_hashes']),'execution_fingerprint':identity['fingerprint'],'checks':checks}
    (ROOT/'artifacts/v15-registered-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':main()
