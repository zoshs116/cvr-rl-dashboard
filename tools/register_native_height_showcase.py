"""Append exactly one native MuJoCo gallery page; preserve existing records."""
import copy
import csv
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import numpy as np

APP=Path(__file__).resolve().parents[1];sys.path.insert(0,str(APP))
from backend.core import Store,DATA,digest
from backend.importer import import_bundle
from backend.identity import execution_identity
from backend.sessions import import_session
from backend.figures import create_figure
from backend.workspace_tree import get_workspace

ART=APP/'artifacts/native-height-showcase-20261105'
ROOT=Path('/home/hyeon/HandStand')
PARENT='6edf97d26ede997be6e5'
JOINTS=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]


def write(path,data):
    with path.open('x') as f:json.dump(data,f,ensure_ascii=False,indent=2)


def preserved(store,before):
    with store.connect() as c:
        for table in ['policies','runs','evaluations','figures','files']:
            if table not in before:continue
            now={r['id']:dict(r) for r in c.execute(f'SELECT * FROM {table}')}
            for old in before[table]:assert now[old['id']]==old,(table,old['id'])
        tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0])
        oldnodes=json.loads(before['workspace_tree'][0]['document'])['nodes']
        nodes={n['id']:n for n in tree['nodes']}
        for old in oldnodes:assert nodes[old['id']]==old,old['id']
        assert len(nodes)==len(oldnodes)+1


def main():
    if (ART/'REGISTERED.json').exists():
        print((ART/'REGISTERED.json').read_text());return
    summary=json.loads((ART/'RESULTS.json').read_text())
    index=json.loads((ART/'videos/INDEX.json').read_text())
    plan=json.loads((ART/'PLAN.json').read_text())
    assert len(index['entries'])==5
    store=Store()
    assert not (ART/'CATALOG_BEFORE.json').exists(),'Inspect partial registration before retrying.'
    with store.connect() as c:
        tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        before={t:[dict(r) for r in c.execute('SELECT * FROM "'+t.replace('"','""')+'"')] for t in tables}
        with sqlite3.connect(ART/'catalog_before.sqlite3') as backup:c.backup(backup)
    write(ART/'CATALOG_BEFORE.json',before)
    parent=store.policy(PARENT)
    bundle=DATA/'policies/go2-native-height-showcase-20261105';bundle.mkdir(exist_ok=False)
    for name in ['exported','params','components']:(bundle/name).mkdir()
    shutil.copy2(parent['model_source']['path'],bundle/'exported/policy.onnx')
    for name in ['deploy.yaml','agent.yaml']:shutil.copy2(Path(parent['root'])/'params'/name,bundle/'params'/name)
    stack=copy.deepcopy(parent['execution_stack'])
    for i,e in enumerate(stack):
        dest=bundle/'components'/f'{i:02d}_{Path(e["copy"]).name}'
        shutil.copy2(e['copy'],dest);assert digest(dest)==e['sha256'];e['copy']=str(dest)
    for name,meta in plan['models'].items():
        source=Path(meta['path']);dest=bundle/'components'/f'Native_{name}.pt'
        shutil.copy2(source,dest);assert digest(dest)==meta['sha']
        stack.append(dict(name=f'Native {name}',label=f'보존 {name} · 적용 높이 {meta["heights_cm"]}cm',
            source=str(source),copy=str(dest),sha256=digest(dest),learned=True))
    source_hashes={}
    for name in ['go2_standard_height_vecenv.py','go2_height_reform_continuous.py',
            'go2_height_supported_logits.py','evaluate_go2_height_reform_command.py',
            'go2_shared_height_world.py','go2_universal_geometry_probe.py','score_go2_presentation_one_step.py']:
        source=ROOT/'scripts/analysis'/name
        if source.exists():
            dest=bundle/'components'/name;shutil.copy2(source,dest)
            source_hashes[str(source)]=digest(source)
            stack.append(dict(name=name,label='평가·실행 경로 보존 자료',source=str(source),copy=str(dest),sha256=digest(dest),learned=False))
    write(bundle/'manifest.json',dict(release='자체 MuJoCo PPO · 7–11cm 보존 성공본',
        collection_not_one_universal_checkpoint=True,model_assignment=plan['models'],
        source_results=str(ART/'RESULTS.json'),no_new_training=True))
    policy=import_bundle(store,bundle,'Go2 · 자체 MuJoCo PPO · 7–11cm 성공본',training=False)
    policy.update(algorithm='자체 MuJoCo PPO · 보존 모델 F/H',execution_stack=stack,control_dt=.02,
        stack_note='높이별 보존 실행 모음: 7–10cm=F, 11cm=H. 하나의 공통 모델 성능이 아닙니다. ONNX 구조도는 동결 A 부분만이며 전체 실행은 추가 PT·교정 코드·기하 설정을 포함합니다.',
        training_note='새 학습 없이 기존 최적 계열을 재평가·기록. 공식 mjlab/RSL-RL 재학습 연구와 별도입니다.',
        runtime_contract=dict(task='one drop then infinite lower flat',models=plan['models'],
            friction=.4,policy_step_s=.02,physics_step_s=.002,physical_end_s=25.,n=128,offset=99000000,
            one_common_checkpoint=False,role_balanced=False,commands={'F':0,'H':2},
            not_GUI_DDS_Isaac_real_robot_rates=True),
        provenance=dict(capture_plan=dict(source_hashes=source_hashes),results=str(ART/'RESULTS.json'),
            render_index=str(ART/'videos/INDEX.json'),selection_plan=str(ART/'PLAN.json')))
    store.save_policy(policy);pid=policy['id']
    root=DATA/'sessions/native-height-showcase-20261105';root.mkdir(exist_ok=False)
    media=[];events=[];specs={};records=[];fields=None
    def spec(key,label,unit,category):specs[key]=dict(display_name=label,unit=unit,category=category,source='같은 native MuJoCo 실행 기록')
    for e in index['entries']:
        cm=e['height_cm'];case=e['case'];row=e['row']
        with np.load(Path(e['source_result']).parent/'CAPTURE.npz') as z:
            s=z['states'][:,case].copy();m=z['mechanical'][:,case].copy()
        data={'time_s':s[:,40]}
        for j,axis in enumerate('xyz'):
            for key,values in [(f'base/{axis}',m[:,j]),(f'base/v{axis}',m[:,7+j]),(f'base/w{axis}',m[:,10+j])]:
                data[key]=values;spec(key,key,'m' if '/v' not in key and '/w' not in key else 'm/s' if '/v' in key else 'rad/s','몸 움직임')
        for j,joint in enumerate(JOINTS):
            for q,val,unit in [('position',m[:,13+j],'rad'),('velocity',m[:,25+j],'rad/s'),('target',m[:,52+j],'rad')]:
                key=f'joint/{joint}/{q}';data[key]=val;spec(key,f'{joint} {q}',unit,'관절')
        for f,leg in enumerate(['FL','FR']):
            key='load/'+leg+'_BW';data[key]=s[:,41+f]/s[:,39];spec(key,leg+' 아래단 수직하중','BW','실제 지지')
            for j,axis in enumerate('xyz'):
                key=f'foot/{leg}/{axis}';data[key]=m[:,(49 if f==0 else 46)+j];spec(key,key,'m','발 위치')
        for key,values,label,unit in [
            ('quality/gx',s[:,10],'핸드스탠드 자세 정렬',''),
            ('quality/yaw_deg',np.rad2deg(s[:,7]),'방향 오차','deg'),
            ('quality/rear_BW',s[:,30:32].sum(1)/s[:,39],'뒷발 지지','BW'),
            ('quality/body_speed',np.linalg.norm(s[:,94:96],axis=1),'몸 수평속도','m/s'),
            ('quality/native_mode',s[:,0],'기존 전환기 단계',''),
            ('quality/recovered_once',(s[:,40]>=row['settled_complete_time']).astype(float),'회복 최초 확인 사건 이력','')]:
            data[key]=values;spec(key,label,unit,'동작 품질')
        if fields is None:fields=list(data)
        assert fields==list(data)
        for k in range(e['first_step'],e['last_step']+1):records.append([0,cm,k,*[float(data[f][k]) for f in fields]])
        v=copy.deepcopy(e['media']);v['source']='MuJoCo'
        shutil.copy2(ART/'videos'/v['path'],root/v['path']);assert digest(root/v['path'])==e['video_sha'];media.append(v)
        for label,t in [('첫발 아래단 지지',row['entry']),('양발 아래단 지지',row['pair']),
            ('균형1초 확인',row['settled_complete_time']),('추가2초 지지 유지',row['settled_complete_time']+2),('25초 전체 관찰 끝',25.)]:
            events.append(dict(env='0',episode=str(cm),step=int(abs(s[:,40]-t).argmin()),label=label,origin='verified_single_drop_events'))
    with (root/'trace.csv').open('x',newline='') as f:
        w=csv.writer(f);w.writerow(['env_id','episode_id','step',*fields]);w.writerows(records)
    rates=' · '.join(f'{r["height_cm"]}cm {r["functional"]}/128 ({r["functional"]/1.28:.1f}%)' for r in summary['heights'])
    doc=dict(schema_version=1,policy_id=pid,model_sha256=policy['model_source']['sha256'],
        execution_identity=execution_identity(policy),trace='trace.csv',signal_specs=specs,media=media,events=events,
        metadata=dict(name='7·8·9·10·11cm · 성공 영상 5개',default_episode='7',default_step=index['entries'][0]['first_step'],
            simulator='MuJoCo',display_note='한 페이지에 높이별 성공 영상 5개. 환경·에피소드의 7/8/9/10/11은 높이(cm)입니다. 0.5배속이며 회복 뒤에도 실제 25초까지 기록했습니다. 성공률 그래프는 학습·평가 → 정리 그래프에 있습니다.',
            context=rates+' | 각128회 전체 시작 평가; 영상은 선정 성공 사례이며 성공률의 표본이 아닙니다.',
            outcome_label='보존 성공본 · F(7–10cm) / H(11cm)',
            outcome_scope='기능적 회복 기준과 깔끔한 하강 경로 기준을 별도 공개합니다. 11cm는 다른 H 체크포인트·명령2입니다. 좌우 균등 표본·GUI·Isaac·실기 성공률이 아닙니다. 모서리 재접촉은 별도 집계합니다.',
            outcome={'first_tread_success':True},episode_assessments={str(e['height_cm']):e for e in index['entries']},
            conditions=dict(heights_cm=[7,8,9,10,11],physical_drops=1,lower_floor='infinite flat',friction=.4,offset=99000000,n_per_height=128),
            state_timing='pre-command state; joint target is previous20ms interval',
            recording_method='Recorded mechanical poses rendered with MuJoCo offscreen; no re-simulation, interpolation or state padding.',
            missing=['실기 센서','입력 전체','실제 구동 토크','높이별 3D 장면: 잘못된 공통 바닥을 피하려고 영상만 연결'],artifacts=[]))
    write(root/'session.json',doc);run=import_session(store,root)
    assert len(run['episodes'])==len(run['media'])==5
    policy['preferred_run_id']=run['id'];store.save_policy(policy)
    figures=[]
    for key,title,definition in [
        ('functional','높이별 회복·지지 유지 성공률','실제 순차 지지 하강 + 회복 자세1초 확인 +2초 지지 유지. 절대 yaw·하강시간만으로 탈락시키지 않는 기존 기능적 기준.'),
        ('clean','높이별 깔끔한 순차 하강·회복 성공률','기능적 회복 기준 + 마지막 공중 하강 경로의 clean 판정. 모든 순간의 무미끄럼·무재접촉을 보증하는 기준은 아님.')]:
        fig=create_figure(store,pid,dict(title=title,kind='success_rate',
            condition='한 단 후 평지 · 높이별128회 · 7–10cm F /11cm H',
            caption='동일 시작ID 묶음. H는 별도 체크포인트·전진명령 조건. 영상5개에서 추정한 성공률이 아닙니다.',
            success_definition=definition,source_note=str(ART/'RESULTS.json')+'; 각 source_result·SHA 연결',
            groups=[dict(label=f'{r["height_cm"]}cm · {r["model"]}',successes=r[key],trials=r['n']) for r in summary['heights']]),[ART])
        figures.append(fig)
    get_workspace(store);pageid='policy-'+pid
    with store.lock,store.connect() as c:
        c.execute('BEGIN IMMEDIATE');tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0])
        page=next(n for n in tree['nodes'] if n['id']==pageid)
        assert any(n['id']=='3b55aa82a70c465aade2' and n['kind']=='folder' for n in tree['nodes'])
        page.update(name='자체 MuJoCo PPO · 7–11cm 성공본',parent_id='3b55aa82a70c465aade2',
            target=dict(policy_id=pid,view='signals',run_id=run['id'],env='0',episode='7',step=index['entries'][0]['first_step'],state={'replayOpen':True,'mediaSource':'MuJoCo'}))
        tree['revision']+=1;c.execute('UPDATE workspace_tree SET document=? WHERE id=1',(json.dumps(tree,ensure_ascii=False),))
    preserved(store,before)
    result=dict(policy_id=pid,run_id=run['id'],page_id=pageid,videos=5,figures=[f['id'] for f in figures],pages_added=1,
        rates=[{k:r[k] for k in ['height_cm','model','functional','clean','durable','n']} for r in summary['heights']],
        url=f'http://127.0.0.1:8765/?policy={pid}&view=signals&page={pageid}',
        figure_url=f'http://127.0.0.1:8765/?policy={pid}&view=figures&page={pageid}',old_catalogue_and_pages_preserved=True)
    write(ART/'REGISTERED.json',result);print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
