"""Audit every registered replay: finalized files, source clocks and real UI."""
import argparse
import io
import json
from pathlib import Path
import sys
import time
import urllib.request

import numpy as np
from PIL import Image
from rerun.chunk import RrdReader

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.core import Store,digest,dumps
from backend.robot import build_robot_rrd
from backend.recordings import build_rrd
from backend.media_validation import validate_media
from backend.workspace_tree import get_workspace

OUT=ROOT/'artifacts/v24-replay-audit';OUT.mkdir(parents=True,exist_ok=True)
BASE='http://127.0.0.1:8765'


def save(name,document):
    (OUT/name).write_text(dumps(document))


def backend_audit():
    store=Store();report={'scenes':[],'media':[],'errors':[]}
    for policy in store.policies():
        for run in store.runs(policy['id']):
            if not run.get('robot'):continue
            for episode in run['episodes']:
                env=str(episode['env']);ep=str(episode['episode'])
                entry={'policy_id':policy['id'],'run_id':run['id'],'version':run['name'],
                       'env':env,'episode':ep,'label':episode.get('label',ep)}
                try:
                    path=build_robot_rrd(store,run['id'],env,ep)
                    reader=RrdReader(path);reader.store()
                    assert len(reader.recordings())==1 and reader.blueprints()
                    chunks=list(reader.stream().to_chunks())
                    pose=next(c.to_record_batch() for c in chunks if c.entity_path.lstrip('/')=='robot/base_pose')
                    expected=store.table(run['id'],env,ep,run['robot']['base_pose'].get('position',[])).to_pydict()
                    assert pose['step'].to_pylist()==expected['_step']
                    positions=np.array([v[0] for v in pose['Transform3D:translation'].to_pylist()])
                    original=np.array([expected[name]for name in run['robot']['base_pose']['position']]).T
                    assert np.allclose(positions,original,atol=1e-5)
                    metrics=json.loads(path.with_suffix('.metrics.json').read_text())
                    assert metrics['size']==path.stat().st_size and not metrics['sensor_errors']
                    sensors=[f for f in run.get('sensor_frames',[])if str(f.get('env','0'))==env and str(f.get('episode','0'))==ep]
                    entry.update(rrd=str(path),bytes=path.stat().st_size,min_step=min(expected['_step']),
                                 max_step=max(expected['_step']),sensor_frames=len(sensors),footer_verified=True,
                                 pose_matches_source=True,sensor_files=[])
                    spatial=next((f for f in sensors if f['kind'] in ['elevation','pointcloud']),None)
                    if spatial:
                        for mode in ['scene','points']:
                            sensor_path=build_rrd(store,run['id'],env,ep,spatial['kind'],str(spatial.get('id',spatial['kind'])),mode)
                            RrdReader(sensor_path).store()
                            entry['sensor_files'].append({'view':mode,'path':str(sensor_path),'bytes':sensor_path.stat().st_size})
                    clock=list(zip(expected['_step'],expected['_time']))
                    for media in run.get('media',[]):
                        if str(media.get('env','0'))!=env or str(media.get('episode','0'))!=ep:continue
                        path=Path(media['file']['path'])
                        assert digest(path)==media['file']['sha256']
                        check=validate_media(path,media,clock)
                        report['media'].append({'run_id':run['id'],'episode':ep,'label':media['label'],'source':media.get('source'),**check})
                    entry['status']='passed'
                except Exception as exc:
                    entry['status']='failed';entry['error']=str(exc);report['errors'].append(entry.copy())
                report['scenes'].append(entry);save('backend.json',report)
                print('BACKEND',entry['status'],run['name'],ep,entry.get('error',''),flush=True)
    report['status']='passed' if not report['errors'] else 'failed';save('backend.json',report)
    print('BACKEND_TOTAL',len(report['scenes']),len(report['media']),report['status'],flush=True)


def browser_audit():
    from playwright.sync_api import sync_playwright,expect
    store=Store();evidence=json.loads((OUT/'backend.json').read_text())
    assert evidence['status']=='passed'
    report={'scenes':[],'errors':[],'page_errors':[],'console_errors':[]}
    nodes=get_workspace(store)['nodes']
    with sync_playwright()as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox','--enable-unsafe-swiftshader'])
        page=browser.new_page(viewport={'width':1680,'height':1100})
        page.on('pageerror',lambda e:report['page_errors'].append(str(e)))
        page.on('console',lambda m:report['console_errors'].append(m.text) if m.type=='error' else None)
        try:
            last_policy=None
            for entry in evidence['scenes']:
                result={k:entry[k]for k in ['policy_id','run_id','version','env','episode','label']}
                try:
                    if last_policy!=entry['policy_id']:
                        node=next(n for n in nodes if n.get('target',{}).get('policy_id')==entry['policy_id'])
                        page.goto(f'{BASE}/?policy={entry["policy_id"]}&page={node["id"]}&view=signals',wait_until='domcontentloaded')
                        selector='정책 버전' if store.policy(entry['policy_id']).get('kind')=='comparison' else '자료 묶음'
                        expect(page.get_by_label(selector,exact=True)).to_be_visible(timeout=30000)
                        toggle=page.get_by_role('button',name='3D · 영상',exact=True)
                        if toggle.count():toggle.click()
                        last_policy=entry['policy_id']
                    selector='정책 버전' if store.policy(entry['policy_id']).get('kind')=='comparison' else '자료 묶음'
                    page.get_by_label(selector,exact=True).select_option(entry['run_id'])
                    scenes=page.get_by_label('조건·장면',exact=True)
                    if scenes.count():scenes.select_option(entry['env']+'|'+entry['episode'])
                    page.wait_for_function("document.querySelector('.recorded-scene-viewer')?.dataset.loadState==='ready'",timeout=65000)
                    host=page.locator('.recorded-scene-viewer')
                    assert host.get_attribute('data-recording-id')
                    assert float(host.get_attribute('data-time-min'))==entry['min_step']
                    assert float(host.get_attribute('data-time-max'))==entry['max_step']
                    expect(host.locator('.viewer-error')).to_have_count(0)
                    page.wait_for_timeout(150)
                    shots=[]
                    for fraction in [.25,.7]:
                        step=round(entry['min_step']+(entry['max_step']-entry['min_step'])*fraction)
                        page.get_by_label('step 직접 입력',exact=True).fill(str(step))
                        page.wait_for_function("([step])=>Math.abs(Number(document.querySelector('.recorded-scene-viewer')?.dataset.viewerStep)-step)<.01",arg=[step],timeout=15000)
                        page.wait_for_timeout(250)
                        image=np.asarray(Image.open(io.BytesIO(host.locator('.sensor-viewport').screenshot())).convert('RGB'))
                        shots.append(image)
                    delta=np.abs(shots[0].astype(float)-shots[1].astype(float)).max(2)
                    assert np.count_nonzero(delta>12)>30,'3D canvas did not visibly change with the recorded pose'
                    result['changed_canvas_pixels']=int(np.count_nonzero(delta>12))
                    result['full_timeline_verified']=True
                    page.screenshot(path=str(OUT/f"{entry['run_id']}-{entry['episode']}.png"))
                    result['status']='passed'
                except Exception as exc:
                    result['status']='failed';result['error']=str(exc);report['errors'].append(result.copy())
                    page.screenshot(path=str(OUT/f"FAILED-{entry['run_id']}-{entry['episode']}.png"))
                report['scenes'].append(result);save('browser.json',report)
                print('BROWSER',result['status'],result['version'],result['episode'],result.get('error','')[:160],flush=True)
            report['status']='passed' if not report['errors'] and not report['page_errors'] else 'failed'
            save('browser.json',report)
        finally:browser.close()
    print('BROWSER_TOTAL',len(report['scenes']),report['status'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['backend','browser']);args=parser.parse_args()
    backend_audit() if args.phase=='backend' else browser_audit()
