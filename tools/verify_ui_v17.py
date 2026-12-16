"""Actual stored simulation data transported through a temporary live source.

This is a transport/UI check, not a real Go2 connection or a new evaluation run.
"""
from pathlib import Path
import json,time,threading,urllib.request,io,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright,expect
from backend.core import Store,ROOT

OUT=ROOT/'artifacts';store=Store();pid='8d619640cc193b9110cb';run=store.run('31108f87ed756a83d4e3');raw=store.table(run['id'],'0','0').to_pydict()
report={'checks':[],'errors':[],'api_errors':[],'scope':'stored simulation values through temporary live receiver; no real robot'}
source_id=None;worker=None;stop=threading.Event()

def send(path,body=None,content_type='application/json'):
    req=urllib.request.Request('http://127.0.0.1:8765/api'+path,data=json.dumps(body).encode() if isinstance(body,dict) else body,method='POST' if body is not None else 'GET',headers={'Content-Type':content_type})
    with urllib.request.urlopen(req,timeout=20) as r:return json.load(r)

def feed():
    try:
        for index in range(150):
            if stop.is_set():return
            i=index%len(raw['_step']);signals={k:v[i] for k,v in raw.items() if k.startswith('joint/') and v[i] is not None}
            send(f'/live-sources/{source_id}/samples',{'stream':'recorded_transport','sequence':index,'source_time':raw['_time'][i],'clock_id':'recorded_simulation_time','joints':{j['name']:raw[f'joint/{j["name"]}/position'][i] for j in run['robot']['joints']},'signals':signals,'base_pose':{'position':[raw['base/'+a][i] for a in 'xyz'],'quaternion_xyzw':[raw['base/q'+a][i] for a in ['x','y','z','w']],'frame_id':'world'}})
            if index%10==0:
                with np.load(run['sensor_frames'][i]['file']['path']) as z:blob=z['world_xyz'].reshape(-1,3).astype('<f4').tobytes()
                send(f'/live-sources/{source_id}/sensors/points?frame_id=world&clock_id=recorded_simulation_time&source_time={raw["_time"][i]}',blob,'application/octet-stream')
            time.sleep(.045)
    except Exception as exc:report['feed_error']=str(exc)

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=browser.new_page(viewport={'width':1600,'height':1050})
    page.on('pageerror',lambda e:report['errors'].append(str(e)))
    page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
    def check(s):report['checks'].append(s);print(s,flush=True)
    try:
        page.goto(f'http://127.0.0.1:8765/?policy={pid}&view=model',wait_until='networkidle');page.get_by_role('button',name='학습·평가',exact=True).click()
        expect(page.get_by_role('tab',name='정리 그래프',exact=True)).to_have_attribute('aria-selected','true');expect(page.locator('.saved-figure')).to_have_count(2)
        page.locator('.saved-figure img').first.wait_for();page.wait_for_function('Array.from(document.querySelectorAll(".saved-figure img")).every(i=>i.complete&&i.naturalWidth>0)')
        page.screenshot(path=str(OUT/'v17-figures.png'));page.locator('.saved-figure .figure-image').first.click();dialog=page.get_by_role('dialog');expect(dialog.locator('.expanded-figure-image')).to_be_visible();page.keyboard.press('Escape');check('Results opens saved figures first; both actual-data figures load and expand')
        source=send('/live-sources',{'policy_id':pid,'reference_run_id':run['id'],'label':'검증V17 기록 전송','source_type':'recorded_transport_test','mapping_confirmed':True,'world_frame':'world','pose_source':'odometry','topics':{'joint_states':'/cvr_test/joints','odom':'/cvr_test/odom','points':'/cvr_test/points','image':'/cvr_test/image'}});source_id=source['id'];send(f'/live-sources/{source_id}/start',{})
        # One source video frame, losslessly encoded for the camera transport test.
        import imageio_ffmpeg
        reader=imageio_ffmpeg.read_frames(run['media'][0]['file']['path']);meta=next(reader);rgb=next(reader);reader.close();image=Image.frombytes('RGB',tuple(meta['size']),rgb);buffer=io.BytesIO();image.save(buffer,format='PNG');send(f'/live-sources/{source_id}/sensors/image?frame_id=test_camera&clock_id=recorded_simulation_time',buffer.getvalue(),'application/octet-stream')
        page.goto(f'http://127.0.0.1:8765/?policy={pid}&view=live',wait_until='networkidle');page.get_by_label('실시간 수신 설정',exact=True).select_option(source_id)
        worker=threading.Thread(target=feed,daemon=True);worker.start();page.locator('.live-rerun-host canvas').wait_for(timeout=90000)
        page.locator('select[aria-label="실시간 확인 부위"]:visible').select_option('FR_calf_joint');expect(page.locator('.live-viewer')).to_have_attribute('data-highlight-joint','FR_calf_joint',timeout=90000)
        page.locator('.live-graphs .chart-canvas canvas').first.wait_for(timeout=30000);expect(page.locator('.live-summary')).to_contain_text('저장 자료 전송 검사');page.wait_for_function('Number(document.querySelector(".live-viewer").dataset.step)>5')
        page.get_by_role('button',name='화면 맞춤',exact=True).click();page.wait_for_timeout(500);picture=np.array(Image.open(io.BytesIO(page.locator('.live-rerun-host canvas').screenshot())).convert('RGB'));region=picture[50:,:int(picture.shape[1]*.57)].astype(int);gray=(region.max(2)-region.min(2)<35)&(region.min(2)<140);assert gray.sum()>300,int(gray.sum());report['visible_robot_pixels']=int(gray.sum());page.screenshot(path=str(OUT/'v17-live-transport.png'));check('Stored actual joint/pose, point and camera data reach embedded Rerun with matching joint graphs and reset view')
        page.get_by_role('button',name='화면 정지',exact=True).click();step=page.locator('.live-viewer').get_attribute('data-step');time.sleep(.4);expect(page.locator('.live-viewer')).to_have_attribute('data-step',step);page.get_by_role('button',name='최신 따라가기',exact=True).click();page.wait_for_function('(s)=>Number(document.querySelector(".live-viewer").dataset.step)>s',arg=int(step));check('Display pause holds the cursor while receiving continues; latest resumes')
        page.locator('.live-rerun-host canvas').evaluate('(e)=>e.dataset.persistV17="same"');page.get_by_role('button',name='확대해서 분석',exact=True).click();d=page.get_by_role('dialog',name='실시간 3D 확대 분석',exact=True);expect(d.locator('canvas').first).to_have_attribute('data-persist-v17','same');page.locator('select[aria-label="실시간 확인 부위"]:visible').select_option('FL_calf_joint');expect(page.locator('.live-viewer')).to_have_attribute('data-highlight-joint','FL_calf_joint');page.screenshot(path=str(OUT/'v17-live-expanded.png'));page.keyboard.press('Escape');check('Live enlargement reuses the same canvas and changes the selected joint')
        stop.set();worker.join(timeout=10);send(f'/live-sources/{source_id}/stop',{});page.get_by_role('button',name='수신 준비',exact=True).wait_for();data=send(f'/live-sources/{source_id}/buffer');assert data['snapshot']['frames'] and data['snapshot']['frames'][0]['clock_id']=='recorded_simulation_time';assert 'feed_error' not in report,report
        check('Stopping preserves exportable recent raw signals with original clock metadata')
        page.goto(f'http://127.0.0.1:8765/?policy={pid}&view=figures',wait_until='networkidle')
        for width in [1280,768,390]:
            page.set_viewport_size({'width':width,'height':900});page.wait_for_timeout(100);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),width
        page.screenshot(path=str(OUT/'v17-figures-mobile.png'));assert not report['errors'],report['errors'];assert not report['api_errors'],report['api_errors'];report['status']='passed'
    except Exception as exc:report.update(status='failed',failure=str(exc));page.screenshot(path=str(OUT/'v17-browser-failure.png'));raise
    finally:
        stop.set()
        if worker:worker.join(timeout=20)
        if source_id:page.request.delete('http://127.0.0.1:8765/api/live-sources/'+source_id)
        (OUT/'v17-browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));browser.close()
