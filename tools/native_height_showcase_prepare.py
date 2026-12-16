"""One local dashboard collection; native PPO only, never touches mjlab study.

Freeze the preserved F controller for 7--10cm, H for11cm. Label that difference;
do not assemble per-height results into a claim about one universal policy.
Reuses the128-case11cm reference and evaluates the other four at identical
case IDs. No training, DDS, server restart, or existing catalogue/source edits.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import subprocess

import numpy as np
import torch

ROOT=Path('/home/hyeon/HandStand')
APP=Path('/home/hyeon/policy-inspector')
OUT=APP/'artifacts/native-height-showcase-20261105'
N=128
OFFSET=99000000
F=ROOT/'logs/height_causal_foundation_20261103/demonstrated_F_selected.pt'
H=ROOT/'logs/height_reformulation_20261104/continuous_9band_replay_from4_seed107/update_6.pt'
H_RESULT=ROOT/'logs/standard_height_ppo_20261104/phase08_preserved_11cm/H_h110/RESULT.json'


def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()


def write(p,d):
    with Path(p).open('x') as f:json.dump(d,f,ensure_ascii=False,indent=2)


def register():
    OUT.mkdir(exist_ok=True)
    p=OUT/'PLAN.json'
    if p.exists():return json.loads(p.read_text())
    plan=dict(scope='one new local dashboard page, five successful recorded native MuJoCo examples and rate figures',
        model_selection='preserved strong F7--10; preserved H11. Not one model at all heights; no new learning or hyperparameter search.',
        n=N,offset=OFFSET,heights_cm=[7,8,9,10,11],models={
            'F':dict(path=str(F),sha=sha(F),command=0,heights_cm=[7,8,9,10]),
            'H':dict(path=str(H),sha=sha(H),command=2,heights_cm=[11])},
        H_existing_evaluation=str(H_RESULT),H_evaluation_sha=sha(H_RESULT),
        functional='supported sequential descent +1s recovered posture within4.5s +2s support maintenance; no absolute yaw/descent-speed rejection',
        clean='same functional result with last airborne foot paths clean; edge_recontact also shown separately',
        durable='functional success and no irreversible support/posture/rear-support break or physical fall through25s',
        video_selection='first clean + no-recontact + durable case in source order; fallback clean+durable, then functional+durable with explicit label',
        video_window='from0.6s before first recorded flight through25s, no cutoff at success; 0.5x playback',
        rates_not_estimated_from_selected_videos=True,old_models_logs_pages_preserved=True,
        active_mjlab_study_not_used_or_changed=True)
    assert plan['models']['F']['sha']=='b03bcae51ce0ab0d9b55f5ff45b5fa46ce1ca4b67282d92ac1886e1a3ca58331'
    assert plan['models']['H']['sha']=='67acd87e2c5d0b5ce18634c8a4fca13f8d7c90b2b69eafa115c75e8e1bd9d894'
    write(p,plan);return plan


def evaluate(height):
    register();assert height in [7,8,9,10]
    sys.path.insert(0,str(ROOT/'scripts/analysis'))
    from go2_standard_height_vecenv import FrozenHeightVecEnv
    from find_go2_joint20_support_rescue import FIELDS
    from evaluate_go2_rescue_map_height import scorer
    from audit_go2_event80_recovery_claim import first_elapsed
    torch.set_num_threads(1)
    folder=OUT/f'eval_{height:02d}cm_F'
    if (folder/'RESULT.json').exists():
        print('REUSE',folder,flush=True);return
    folder.mkdir(exist_ok=True)
    if any((folder/name).exists() for name in ['CAPTURE.npz','CONTACT.npz']):
        raise RuntimeError(f'Incomplete recorded artifacts must be inspected, not overwritten: {folder}')
    start_file=folder/('START.json' if not (folder/'START.json').exists() else f'RETRY_{os.getpid()}.json')
    write(start_file,dict(pid=os.getpid(),height_cm=height,n=N,offset=OFFSET,model='F',
        source=str(F),sha=sha(F),training_updates=0,time=time.time()))
    h=height/100.;env=FrozenHeightVecEnv('F',h,N,OFFSET,0)
    ss=[];mm=[];high=[];start=time.perf_counter()
    for k in range(1101):
        ss.append(env.state.copy());mm.append(env.bridge.mechanical().copy())
        if k==1100:break
        with torch.inference_mode():action=env.frozen_action(env.get_observations())
        env.step(action);high.append(env.bridge.deliberate_substeps()[:,:,FIELDS].copy())
        if k%200==0:print('SHOWCASE_EVAL',height,k,'/1100',round(time.perf_counter()-start,1),flush=True)
    ss=np.array(ss);mm=np.array(mm);high=np.concatenate(high,axis=1);rows=[];score=scorer(h)
    for i in range(N):
        raw=np.zeros((high.shape[1],96));raw[:,FIELDS]=high[i]
        row=score(i,ss[:,i],mm[:,i],raw.copy(),'single')
        entry=row['entry'] if row['entry'] is not None else np.inf
        bad=((raw[:,12]<.3)|(raw[:,94:96].sum(1)>.2*raw[:,13])|(raw[:,84:86].sum(1)<.25*raw[:,13]))&(raw[:,0]>=entry)
        j=first_elapsed(bad,raw[:,0],.04)
        row['whole_horizon_break']=None if j is None else float(raw[j,0]);rows.append(row)
    np.savez_compressed(folder/'CAPTURE.npz',states=ss,mechanical=mm)
    np.savez_compressed(folder/'CONTACT.npz',values=high,fields=FIELDS)
    d=dict(height=h,n=N,offset=OFFSET,kind='F',command=0,rows=rows,
        counts={k:sum(r['metrics'][k] for r in rows) for k in rows[0]['metrics']},
        checkpoint=str(F),checkpoint_sha=sha(F),physical_start=3.,physical_end=25.,
        optimizer_updates=0,single_drop_then_infinite_flat=True,seconds=time.perf_counter()-start)
    write(folder/'RESULT.json',d);print('SHOWCASE_RESULT',height,d['counts'],flush=True)


def summarize():
    register();records=[]
    for cm in [7,8,9,10,11]:
        result=H_RESULT if cm==11 else OUT/f'eval_{cm:02d}cm_F/RESULT.json'
        d=json.loads(result.read_text());assert d['n']==N and d['offset']==OFFSET
        rows=d['rows'];durable=lambda r:r['metrics']['settled_functional_then2s'] and r.get('whole_horizon_break') is None and not r['metrics']['full_horizon_fall']
        pools=[('clean_no_recontact',[r for r in rows if durable(r) and r['metrics']['settled_clean_then2s'] and not r['metrics']['edge_recontact']]),
               ('clean',[r for r in rows if durable(r) and r['metrics']['settled_clean_then2s']]),
               ('functional_with_recontact_possible',[r for r in rows if durable(r)])]
        category,pool=next((name,pool) for name,pool in pools if pool)
        row=pool[0]
        records.append(dict(height_cm=cm,model='H' if cm==11 else 'F',n=N,offset=OFFSET,
            source_result=str(result),source_result_sha=sha(result),
            functional=d['counts']['settled_functional_then2s'],clean=d['counts']['settled_clean_then2s'],
            durable=sum(durable(r) for r in rows),physical_falls=d['counts']['full_horizon_fall'],
            edge_recontact=d['counts']['edge_recontact'],video_case=row['case'],video_category=category,row=row))
    write(OUT/'RESULTS.json',dict(heights=records,source_plan_sha=sha(OUT/'PLAN.json'),
        same128_caseIDs_all_heights=True,not_same_checkpoint_for11cm=True))
    print('SHOWCASE_SUMMARY',json.dumps([{k:v for k,v in r.items() if k!='row'} for r in records]),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--height',type=int);p.add_argument('--summarize',action='store_true')
    a=p.parse_args()
    if a.summarize:summarize()
    elif a.height:evaluate(a.height)
    else:
        register()
        # Geometry installation patches functions in memory and cannot be repeated
        # safely within the same process. Preserve a clean interpreter per height.
        for cm in [7,8,9,10]:
            subprocess.run([sys.executable,str(Path(__file__).resolve()),'--height',str(cm)],check=True)
        summarize()
