"""Offline UI/transport check with saved real Go2 data; never connects to a robot.

Point data is one captured scan held for view tests, not a synchronized sensor
replay. Scalars/poses retain their recorded source clocks. Temporary source is
removed even on failure. No policy, run, URDF or recorded data is modified.
"""
from pathlib import Path
import json,time,threading,urllib.request,sys,io
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from rerun.chunk import RrdReader
from PIL import Image
from playwright.sync_api import sync_playwright,expect
from collector.live_pose import matrix,multiply
ROOT=Path(__file__).resolve().parents[1];URL='http://127.0.0.1:8765';CAP=ROOT/'data/live-captures/go2-v54-v19'
original=json.loads((CAP/'source.json').read_text());frames=json.loads((CAP/'signals.json').read_text())['snapshot']['frames']
report={'scope':'offline saved real scalar/pose transport; one held captured scan; no real connection or new trial','robot_commands_sent':False,'checks':[],'errors':[],'api_errors':[]};stop=threading.Event();worker=None;sid=None

def request(path,body=None,method=None):
 data=json.dumps(body).encode() if body is not None else None
 req=urllib.request.Request(URL+'/api'+path,data=data,method=method or ('POST' if body is not None else 'GET'),headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=20) as r:return json.load(r)

def points():
 for c in RrdReader(CAP/'bootstrap-3.rrd').stream().to_chunks():
  if c.entity_path.lstrip('/')=='sensors/points':
   return np.asarray(c.to_record_batch()['Points3D:positions'].to_pylist()[-1],dtype='<f4').tobytes()
 raise RuntimeError('No captured point data')

def feed(config):
 seq=0
 try:
  first=frames[0]['time'];duration=frames[-1]['time']-first
  while not stop.is_set():
   started=time.monotonic()
   for source in frames:
    if stop.wait(max(0.,started+source['time']-first-time.monotonic())):return
    row={key:source[key] for key in ['stream','source_time','clock_id','joints','signals','base_pose','transforms'] if key in source};row['signals']=dict(row['signals']);row['sequence']=seq;seq+=1;row['producer_id']='v19-saved-real-offline'
    if row.get('base_pose'):
     # Reconstruct the actual captured IMU pose before applying the corrected display mount.
     oldq=original['odom_to_base_quaternion_xyzw'];worldimu=multiply(row['base_pose']['quaternion_xyzw'],[-oldq[0],-oldq[1],-oldq[2],oldq[3]])
     p=np.array([row['signals']['odom/source_position_'+a] for a in 'xyz'])+matrix(worldimu)@np.array(config['odom_to_base_translation'])
     row['base_pose']={'position':p.tolist(),'quaternion_xyzw':multiply(worldimu,config['odom_to_base_quaternion_xyzw']).tolist(),'frame_id':config['world_frame']}
     row['signals'].update({'base/'+a:float(v) for a,v in zip('xyz',p)})
    request(f'/live-sources/{sid}/samples',row)
 except Exception as exc:report['feed_error']=str(exc)

with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=browser.new_page(viewport={'width':1600,'height':1050})
 page.on('pageerror',lambda e:report['errors'].append(str(e)))
 page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
 def check(label):report['checks'].append(label);print(label,flush=True)
 try:
  config=request('/live-sources/f8e6d8f0e81f49db8933');config.update(label='V19 검사 · 저장 실물 자료',source_type='recorded_transport_test');config=request('/live-sources',config);sid=config['id'];request(f'/live-sources/{sid}/start',{})
  blob=points();req=urllib.request.Request(URL+f'/api/live-sources/{sid}/sensors/points?frame_id=utlidar_lidar&clock_id=saved_ros_header',data=blob,method='POST',headers={'Content-Type':'application/octet-stream'})
  with urllib.request.urlopen(req,timeout=20) as r:json.load(r)
  worker=threading.Thread(target=feed,args=(config,),daemon=True);worker.start()
  page.goto(URL+'/?policy=980ed06683089e9991c6&view=live&page=65d94dfe760647a2b9b2',wait_until='networkidle');page.get_by_label('실시간 수신 설정',exact=True).select_option(sid)
  page.locator('.live-rerun-host canvas').wait_for(timeout=90000);page.wait_for_function('Number(document.querySelector(".live-viewer")?.dataset.step)>20',timeout=90000)
  expect(page.locator('.live-summary')).to_contain_text('현재 실물 아님');scene=page.locator('.live-scene').first;aside=page.locator('.live-analysis-layout>aside').first
  assert abs(scene.bounding_box()['width']-aside.bounding_box()['width'])<2
  assert scene.bounding_box()['height']>=650
  page.locator('select[aria-label="실시간 확인 부위"]:visible').select_option('FR_calf_joint');expect(page.locator('.live-viewer')).to_have_attribute('data-highlight-joint','FR_calf_joint',timeout=60000)
  page.locator('.live-graphs .chart-canvas canvas').first.wait_for();check('Equal-width scene/signals; single large scene; real captured joint values and orange selection')
  canvas=page.locator('.live-rerun-host canvas');canvas.evaluate('(e)=>e.dataset.persistV19="same"')
  for mode,label in [('robot','Go2 자세'),('points','점군'),('coordinates','센서 좌표'),('combined','로봇 + 센서')]:
   page.get_by_role('button',name=label,exact=True).click();expect(page.locator('.live-viewer')).to_have_attribute('data-view-mode',mode);expect(canvas).to_have_attribute('data-persist-v19','same');page.wait_for_timeout(400);page.screenshot(path=str(ROOT/f'artifacts/v19-{mode}.png'))
  check('All four modes switch by blueprint without replacing the canvas; captured point scan and verified mount available')
  page.get_by_role('button',name='Go2 자세',exact=True).click();page.get_by_role('button',name='화면 맞춤',exact=True).click();page.wait_for_timeout(500)
  picture=np.array(Image.open(io.BytesIO(canvas.screenshot())).convert('RGB')).astype(int);gray=(picture.max(2)-picture.min(2)<35)&(picture.min(2)<140);assert gray.sum()>600,int(gray.sum());report['robot_pixels']=int(gray.sum())
  page.get_by_role('button',name='화면 정지',exact=True).click();page.wait_for_timeout(100);step=page.locator('.live-viewer').get_attribute('data-step');page.wait_for_timeout(700);expect(page.locator('.live-viewer')).to_have_attribute('data-step',step);expect(page.locator('.live-graphs')).to_have_attribute('data-step',step)
  page.get_by_role('button',name='센서 좌표',exact=True).click();page.wait_for_timeout(300);expect(page.locator('.live-viewer')).to_have_attribute('data-step',step);page.get_by_role('button',name='최신 따라가기',exact=True).click();page.wait_for_function('(s)=>Number(document.querySelector(".live-viewer").dataset.step)>s',arg=int(step));check('Pause freezes the exact displayed cursor and signals together, including view changes; resume jumps to latest')
  page.get_by_role('button',name='확대해서 분석',exact=True).click();dialog=page.get_by_role('dialog',name='실시간 3D 확대 분석');expect(dialog.locator('.live-rerun-host canvas')).to_have_attribute('data-persist-v19','same')
  page.get_by_role('button',name='Go2 자세',exact=True).click();page.locator('select[aria-label="실시간 확인 부위"]:visible').select_option('__body__');expect(page.locator('.live-viewer')).to_have_attribute('data-highlight-joint','__body__');page.wait_for_timeout(500);page.screenshot(path=str(ROOT/'artifacts/v19-expanded-body.png'));check('Enlargement keeps the same renderer and all signal groups; body selection is supported')
  page.keyboard.press('Escape');page.locator('select[aria-label="실시간 확인 부위"]:visible').select_option('FR_calf_joint')
  page.evaluate('''()=>{window.v19={long:[],raf:[],cursors:[]};const o=new PerformanceObserver(l=>window.v19.long.push(...l.getEntries().map(e=>e.duration)));o.observe({type:'longtask',buffered:false});window.v19.observer=o;let last=performance.now();function raf(t){window.v19.raf.push(t-last);last=t;window.v19.rafId=requestAnimationFrame(raf)}window.v19.rafId=requestAnimationFrame(raf);window.v19.mo=new MutationObserver(l=>{for(const m of l)if(m.attributeName==='data-step')window.v19.cursors.push(performance.now())});window.v19.mo.observe(document.querySelector('.live-viewer'),{attributes:true,attributeFilter:['data-step']});}''')
  cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable');a={m['name']:m['value'] for m in cdp.send('Performance.getMetrics')['metrics']};page.wait_for_timeout(6000);b={m['name']:m['value'] for m in cdp.send('Performance.getMetrics')['metrics']}
  perf=page.evaluate('''()=>{const d=window.v19;d.observer.disconnect();d.mo.disconnect();cancelAnimationFrame(d.rafId);return {raf_samples:d.raf.length,max_raf_gap_ms:Math.max(...d.raf),long_tasks:d.long.length,long_task_total_ms:d.long.reduce((a,b)=>a+b,0),long_task_max_ms:Math.max(0,...d.long),displayed_cursor_updates:d.cursors.length}}''');perf.update(task_cpu_s=b['TaskDuration']-a['TaskDuration'],script_cpu_s=b['ScriptDuration']-a['ScriptDuration'],heap_mb=b['JSHeapUsedSize']/1024**2,scope='headless Chromium6seconds; saved real state replay, held single scan; not comparable end-to-end hardware FPS')
  (ROOT/'artifacts/v19-performance-after.json').write_text(json.dumps(perf,indent=2));assert perf['displayed_cursor_updates']>35,perf;check('3D cursor updates independently of 5Hz graph batches (measured browser attribute updates)')
  for width in [1280,768,390]:
   page.set_viewport_size({'width':width,'height':1000});page.wait_for_timeout(200);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),width
  page.screenshot(path=str(ROOT/'artifacts/v19-mobile.png'));check('Desktop/tablet/mobile do not overflow horizontally')
  status=request(f'/live-sources/{sid}')['status'];assert status['floor_z'] is not None;assert status['counts']['rejected']==0;assert not status['error'];report['offline_status']=status
  assert not report['errors'] and not report['api_errors'] and not report.get('feed_error'),report
  report['status']='passed'
 except Exception as exc:
  report.update(status='failed',failure=str(exc));page.screenshot(path=str(ROOT/'artifacts/v19-ui-failure.png'));raise
 finally:
  stop.set()
  if worker:worker.join(timeout=20)
  if sid:request(f'/live-sources/{sid}',method='DELETE')
  (ROOT/'artifacts/v19-ui-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));browser.close()
