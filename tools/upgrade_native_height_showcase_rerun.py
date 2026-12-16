"""Replace this gallery's aggregate entry with five synchronized, mapped runs.

Only this side-task's new gallery is changed. Earlier catalogue rows, source
models, captures, videos and ongoing research are preserved. No training or
physics execution. The removed aggregate catalogue row remains in the backup.
"""
import copy
import csv
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import xml.etree.ElementTree as ET
import numpy as np

APP=Path(__file__).resolve().parents[1];sys.path.insert(0,str(APP))
from backend.core import Store,digest
from backend.identity import execution_identity
from backend.sessions import import_session
from backend.robot import build_robot_rrd,robot_info

ART=APP/'artifacts/native-height-showcase-20261105'
OUT=ART/'rerun_upgrade'
TEMPLATE=APP/'data/sessions/support-rescue-two-successes-20261102'
ROOT=Path('/home/hyeon/HandStand')
JOINTS=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]


def write(path,value):
    with path.open('x') as f:json.dump(value,f,ensure_ascii=False,indent=2)


def snapshot(store):
    if (OUT/'CATALOG_BEFORE.json').exists():return json.loads((OUT/'CATALOG_BEFORE.json').read_text())
    with store.connect() as c:
        names=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        data={t:[dict(r) for r in c.execute('SELECT * FROM "'+t.replace('"','""')+'"')] for t in names}
        with sqlite3.connect(OUT/'catalog_before.sqlite3') as b:c.backup(b)
    write(OUT/'CATALOG_BEFORE.json',data);return data


def register_height(store,policy,old,index,cm):
    done=OUT/f'HEIGHT_{cm:02d}.json'
    if done.exists():
        d=json.loads(done.read_text());store.run(d['run_id']);return d
    e=next(e for e in index['entries'] if e['height_cm']==cm)
    root=Path(old['session_root'])/f'height_{cm:02d}cm';root.mkdir(exist_ok=True)
    if not (root/'robot').exists():shutil.copytree(TEMPLATE/'robot',root/'robot')
    robot=copy.deepcopy(json.loads((TEMPLATE/'session.json').read_text())['robot'])
    meta=json.loads((ROOT/'logs/shared_height_curriculum_20261103/maps'/f'{cm/100:.9f}'.replace('.','p')/'META.json').read_text())
    assert digest(Path(meta['scene']))==meta['scene_sha']==e['scene_sha']
    geoms={g.get('name'):g.attrib for g in ET.parse(meta['scene']).getroot().findall('worldbody/geom')}
    upper=geoms['upper_tread'];floor=geoms['final_floor']
    upperpos=[float(v) for v in upper['pos'].split()];size=[float(v) for v in upper['size'].split()]
    floorz=float(floor['pos'].split()[2]);assert abs(floorz+cm/100)<1e-12
    robot['label']=f'{cm}cm · 같은 기록의 Go2 자세·관절'
    robot['scene_boxes']=[dict(name='upper_tread',center=upperpos,half_size=size,color=[209,219,227]),
        dict(name='lower_flat_display',center=[2.,0.,floorz-.005],half_size=[6.,4.,.005],color=[227,240,232])]
    with np.load(Path(e['source_result']).parent/'CAPTURE.npz') as z:
        s=z['states'][:,e['case']].copy();m=z['mechanical'][:,e['case']].copy()
    # Start with the exact previously displayed trace; add actual recorded
    # quaternion and derived target error. Never invent input/sensor channels.
    with (Path(old['session_root'])/'trace.csv').open(newline='') as f:
        reader=csv.DictReader(f);fields=list(reader.fieldnames)
        rows=[r for r in reader if int(r['episode_id'])==cm]
    assert len(rows)==e['last_step']-e['first_step']+1
    extras=[f'base/q{a}' for a in 'xyzw']+[f'joint/{j}/error' for j in JOINTS]
    assert not set(extras)&set(fields)
    for row in rows:
        k=int(row['step']);assert abs(float(row['time_s'])-s[k,40])<1e-12
        row['episode_id']='0'
        for a,j in zip('xyzw',[4,5,6,3]):row[f'base/q{a}']=float(m[k,j])
        for j,name in enumerate(JOINTS):row[f'joint/{name}/error']=float(m[k,52+j]-m[k,13+j])
    trace=root/'trace.csv'
    if not trace.exists():
        with trace.open('x',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields+extras);writer.writeheader();writer.writerows(rows)
    else:
        with trace.open(newline='') as f:assert list(csv.DictReader(f))==[{k:str(v) for k,v in r.items()} for r in rows]
    norms=np.linalg.norm(m[e['first_step']:e['last_step']+1,3:7],axis=1)
    assert np.max(abs(norms-1))<1e-6
    specs=copy.deepcopy(json.loads((Path(old['session_root'])/'session.json').read_text())['signal_specs'])
    for a in 'xyzw':specs[f'base/q{a}']=dict(display_name='몸통 quaternion '+a,category='몸 자세',unit='',frame_id='world',source='same recorded MuJoCo qpos; wxyz converted to xyzw')
    for name in JOINTS:specs[f'joint/{name}/error']=dict(display_name=name+' 추종오차',joint=name,quantity='error',unit='rad',category='관절',source='recorded target minus recorded position')
    v=copy.deepcopy(e['media']);v.update(env='0',episode='0',source='MuJoCo')
    v['label']=f'{cm}cm · {e["model"]} · 한 발씩 하강·회복 성공'
    target=root/v['path']
    if not target.exists():shutil.copy2(ART/'videos'/v['path'],target)
    assert digest(target)==e['video_sha']
    events=[]
    for event in old['named_events']:
        if str(event['episode'])==str(cm):
            event=copy.deepcopy(event);event['episode']='0';events.append(event)
    metadata=copy.deepcopy(old['metadata']);metadata.update(
        name=f'{cm:02d}cm · {e["model"]} · 순차 하강·회복 성공',default_episode='0',default_step=e['first_step'],
        display_note='실행 기록에서 7·8·9·10·11cm를 골라 보세요. 각 높이의 실제 기록으로 Rerun·영상·관절 신호를 연결했습니다. 영상은0.5배속이며 실제25초까지 관찰했습니다.',
        paired_playback=dict(start_step=e['first_step'],end_step=e['last_step'],start_time_s=float(s[e['first_step'],40]),end_time_s=float(s[e['last_step'],40]),rows=len(rows)),
        conditions=dict(height_cm=cm,model=e['model'],source_case=e['case'],physical_drops=1,lower_floor='infinite flat',friction=.4,n_per_height=128,offset=99000000),
        missing=['실기 센서','전체 정책 입력','실제 구동 토크','점군·높이 입력 원본'],
        episode_assessments={'0':e},
        scene_provenance=dict(source=meta['scene'],sha256=meta['scene_sha'],upper_tread_exact=True,lower_plane_z=floorz,infinite_plane_has_finite_display_extent_only=True),
        state_timing='recorded pre-command state; qpos wxyz -> xyzw; joint target is preceding20ms interval',
        recording_method='Same CAPTURE mechanical poses for Rerun and video; original video preserved. No physics stepping, interpolation, sensor synthesis, or model change.')
    doc=dict(schema_version=1,policy_id=policy['id'],model_sha256=policy['model_source']['sha256'],
        execution_identity=execution_identity(policy),trace='trace.csv',signal_specs=specs,robot=robot,media=[v],events=events,metadata=metadata)
    path=root/'session.json'
    if not path.exists():write(path,doc)
    else:assert json.loads(path.read_text())==doc
    run=import_session(store,root)
    assert len(run['episodes'])==len(run['media'])==1 and len(run['robot']['joints'])==12
    assert robot_info(run,'0','0')['scene']['world_pose']
    rrd=build_robot_rrd(store,run['id'],'0','0');assert rrd.is_file() and rrd.stat().st_size>10000
    from rerun.chunk import RrdReader
    chunks=list(RrdReader(rrd).stream().to_chunks());paths={str(c.entity_path).lstrip('/') for c in chunks}
    assert {'robot/base_pose','environment/upper_tread','environment/lower_flat_display'}<=paths
    for name in JOINTS:assert 'robot/joints/'+name in paths
    # Verify the registered trace, not just the source files.
    table=store.table(run['id'],'0','0').to_pydict();ids=np.asarray(table['_step'],int)
    for axis,j in zip('xyzw',[4,5,6,3]):assert np.max(abs(np.asarray(table['base/q'+axis])-m[ids,j]))<1e-12
    for j,name in enumerate(JOINTS):assert np.max(abs(np.asarray(table[f'joint/{name}/position'])-m[ids,13+j]))<1e-12
    assert np.max(abs(np.asarray(table['_time'])-s[ids,40]))<1e-12
    result=dict(height_cm=cm,run_id=run['id'],name=run['name'],case=e['case'],model=e['model'],episode='0',
        rrd=str(rrd),rrd_sha=digest(rrd),rrd_bytes=rrd.stat().st_size,rows=len(rows),
        video_id=run['media'][0]['id'],video_sha=digest(target),physical_end_s=float(s[ids[-1],40]),
        recorded_joint_error_max=0.,recorded_quaternion_error_max=0.,map_plane_z=floorz,
        joints=12,signal_count=len(run['signals']),sensor_frames=0)
    write(done,result);print('HEIGHT_RERUN_READY',json.dumps(result,ensure_ascii=False),flush=True);return result


def main():
    OUT.mkdir(exist_ok=True)
    if (OUT/'REGISTERED.json').exists():print((OUT/'REGISTERED.json').read_text());return
    original=json.loads((ART/'REGISTERED.json').read_text());store=Store();before=snapshot(store)
    policy=store.policy(original['policy_id']);old=store.run(original['run_id'])
    assert old['policy_id']==policy['id'] and old['session_root']==str(APP/'data/sessions/native-height-showcase-20261105')
    if not (OUT/'PLAN.json').exists():write(OUT/'PLAN.json',dict(scope='only upgrade this new gallery',
        steps=['snapshot catalogue','five independent height runs with original videos','copy verified Go2 URDF and meshes',
            'recorded wxyz->xyzw quaternion and12joint mapping','exact upper box and actual lower plane height',
            'build and inspect five RRDs','one existing page, five named choices','browser verify each video and3D synchronization'],
        protected='all pre-gallery records, models, logs, evaluations and active research',
        no_synthetic_inputs_or_sensors=True,aggregate_catalogue_entry_replaced_but_sources_and_backup_preserved=True))
    index=json.loads((ART/'videos/INDEX.json').read_text());results=[]
    # Catalogue is reverse insertion order: these become07..11 in the menu.
    for cm in [11,10,9,8,7]:results.append(register_height(store,policy,old,index,cm))
    results.sort(key=lambda r:r['height_cm']);first=results[0]
    policy['preferred_run_id']=first['run_id'];store.save_policy(policy)
    with store.lock,store.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        annotations=c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='annotations'").fetchone()
        if annotations:assert c.execute('SELECT count(*) FROM annotations WHERE run_id=?',(old['id'],)).fetchone()[0]==0,'Do not remove a user-annotated aggregate record.'
        tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0])
        page=next(n for n in tree['nodes'] if n['id']==original['page_id'])
        page['target'].update(run_id=first['run_id'],episode='0',env='0',step=index['entries'][0]['first_step'],state=dict(replayOpen=True,mediaSource='MuJoCo'))
        tree['revision']+=1;c.execute('UPDATE workspace_tree SET document=? WHERE id=1',(json.dumps(tree,ensure_ascii=False),))
        # Remove only the just-created aggregate menu entry, not its trace,
        # videos, figures, page or any pre-existing research data.
        cur=c.execute('DELETE FROM runs WHERE id=? AND policy_id=?',(old['id'],policy['id']));assert cur.rowcount==1
    with store.connect() as c:
        for table in ['policies','runs','evaluations','figures','files']:
            now={r['id']:dict(r) for r in c.execute('SELECT * FROM '+table)}
            for row in before.get(table,[]):
                if table=='policies' and row['id']==policy['id']:continue
                if table=='runs' and row['id']==old['id']:continue
                assert now[row['id']]==row,(table,row['id'])
        oldtree=json.loads(before['workspace_tree'][0]['document'])
        tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0]);nodes={n['id']:n for n in tree['nodes']}
        assert len(nodes)==len(oldtree['nodes'])
        for node in oldtree['nodes']:
            if node['id']!=original['page_id']:assert nodes[node['id']]==node
    assert len(store.runs(policy['id']))==5
    final=dict(policy_id=policy['id'],page_id=original['page_id'],runs=results,run_count=5,video_count=5,rrd_count=5,
        old_sources_preserved=True,old_aggregate_catalogue_backup=str(OUT/'catalog_before.sqlite3'),
        unrelated_catalogue_rows_and_pages_unchanged=True,url=original['url'],figure_url=original['figure_url'],figures=original['figures'])
    write(OUT/'REGISTERED.json',final);print(json.dumps(final,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
