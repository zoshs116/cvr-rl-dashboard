"""Register the prepared YOLO flight using the existing controller/session/page APIs."""
import argparse
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store
from backend.controllers import import_controller
from backend.identity import execution_identity
from backend.sessions import import_session,annotations,save_annotation
from backend.workspace_tree import get_workspace,apply_action


def main():
    parser=argparse.ArgumentParser();parser.add_argument('session',type=Path);args=parser.parse_args()
    root=args.session.resolve();store=Store();before=len(store.policies())
    policy=import_controller(store,root)
    manifest=root/'session.json';doc=json.loads(manifest.read_text())
    doc.update(policy_id=policy['id'],controller_sha256=policy['controller_source']['sha256'],execution_identity=execution_identity(policy))
    manifest.write_text(json.dumps(doc,ensure_ascii=False,indent=2,allow_nan=False))
    run=import_session(store,root)
    with (root/'trace.csv').open() as stream:rows=list(csv.DictReader(stream))
    stop=next(e for e in doc['events'] if e['label']=='사람 감지 → 호버')
    resume=next(e for e in doc['events'] if e['label']=='감지 정상 → 경로 재개')
    at=float(rows[stop['step']]['time_s'])+5
    step=min(range(len(rows)),key=lambda i:abs(float(rows[i]['time_s'])-at))
    fields=['yolo/person','safety/pause','yolo/height_ratio','motion/speed','ekf/altitude_m','offboard/tracking_error_xy_m','yolo/confidence','yolo/inference_ms']
    present={s['name'] for s in run['signals']};fields=[field for field in fields if field in present]
    marks=annotations(store,run['id'],'0','0')
    for event in [stop,resume]:
        if not any(m['step']==event['step'] and m['label']==event['label'] for m in marks):
            save_annotation(store,run['id'],{'env':'0','episode':'0','step':event['step'],'label':event['label'],'focus':{'fields':fields,'joint':''}})
    workspace=get_workspace(store)
    folder=next((n for n in workspace['nodes'] if n['kind']=='folder' and n['name']=='드론'),None)
    if folder is None:
        workspace=apply_action(store,{'op':'add_folder','name':'드론'})
        folder=next(n for n in workspace['nodes'] if n['id']==workspace['last_created_id'])
    clip=next(m for m in run['media'] if m['path'].startswith('yolo'))
    existing=next((n for n in workspace['nodes'] if n['parent_id']==folder['id'] and n.get('target',{}).get('policy_id')==policy['id']),None)
    if existing and existing.get('target',{}).get('run_id')!=run['id']:
        workspace=apply_action(store,{'op':'delete','id':existing['id']});existing=None
    if existing is None:
        workspace=apply_action(store,{'op':'add_page','name':'YOLO · 사람 감지·정지·재개','parent_id':folder['id'],
            'target':{'policy_id':policy['id'],'view':'signals','run_id':run['id'],'env':'0','episode':'0','step':step,
                'state':{'mediaSource':'Gazebo','replayOpen':True,'mediaClips':{run['id']+'|Gazebo':clip['id']},
                    'analysis':{'custom':fields,'smoothing':0,'columns':'2'}}}})
        page_id=workspace['last_created_id']
    else:page_id=existing['id']
    # Remove only the new controller's automatically created root shortcut.
    default_id='policy-'+policy['id']
    if any(n['id']==default_id and n.get('parent_id') is None for n in workspace['nodes']):
        workspace=apply_action(store,{'op':'delete','id':default_id})
    result={'policy_id':policy['id'],'run_id':run['id'],'page_id':page_id,'folder_id':folder['id'],'step':step,
        'url':f'http://127.0.0.1:8765/?policy={policy["id"]}&view=signals&page={page_id}',
        'signals':len(run['signals']),'sensor_frames':len(run['sensor_frames']),'media':len(run['media']),
        'policy_count_before':before,'policy_count_after':len(store.policies())}
    (root/'dashboard.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
