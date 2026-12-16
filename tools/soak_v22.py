"""Isolated load/capture/backup check: saved physical samples, no ROS/control.

The scan is held/repeated for throughput testing. The extra20k-point phase is
synthetic repetition of that scan, not new measurements or registration proof.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,os,json,time,threading,subprocess,urllib.request,io
import numpy as np
from playwright.sync_api import sync_playwright,expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store
from backend.workspace_backup import restore_backup
from backend.live_preview import corrected_capture_row
from rerun.chunk import RrdReader
ROOT=Path(__file__).resolve().parents[1];BASE='http://127.0.0.1:8766';PID='980ed06683089e9991c6';RID='c64927f842bd2326f0e2';report={'scope':'isolated local server, saved physical scalar stream, held real scan, synthetic20kpointphase; no robot or ROS','checks':[],'errors':[]};stop=threading.Event();samples_ms=[];sensor_ms=[];sid=None;phase={'points':1428}
def req(path,body=None):
 data=json.dumps(body).encode() if body is not None else None
 r=urllib.request.Request(BASE+'/api'+path,data=data,headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(r,timeout=10) as out:return json.load(out)
with TemporaryDirectory(prefix='cvr-v22-soak-') as temp:
 temp=Path(temp);source=Store();store=Store(temp/'data');store.save_policy(source.policy(PID));store.save_run(source.run(RID))
 def register(value):
  if isinstance(value,dict):
   if {'id','path','sha256'}<=value.keys() and Path(value['path']).is_file():
    with store.connect() as c:c.execute('INSERT OR IGNORE INTO files VALUES(?,?,?,?)',(value['id'],PID,value['path'],value['sha256']))
   for v in value.values():register(v)
  elif isinstance(value,list):
   for v in value:register(v)
 register(source.run(RID));register(source.policy(PID))
 env=os.environ.copy();env['POLICY_INSPECTOR_DATA']=str(store.root)
 log=(ROOT/'artifacts/v22-soak-server.log').open('w');server=subprocess.Popen([str(ROOT/'.venv/bin/python'),'-m','backend.cli','serve','--port','8766'],cwd=ROOT,env=env,stdout=log,stderr=log)
 workers=[]
 try:
  for _ in range(100):
   try:req('/health');break
   except Exception:time.sleep(.1)
  original=json.loads((ROOT/'data/live-captures/go2-v54-v19/source.json').read_text());frames=json.loads((ROOT/'data/live-captures/go2-v54-v19/signals.json').read_text())['snapshot']['frames']
  with source.connect() as c:real=json.loads(c.execute('SELECT document FROM live_sources WHERE id=?',('f8e6d8f0e81f49db8933',)).fetchone()[0])
  cfg={**real,'label':'저장 실물 자료 성능 검사','source_type':'recorded_transport_test','reference_run_id':RID,'state_hz':50,'pose_hz':25,'sensor_hz':10,'history_seconds':30,'max_samples':6000,'points_transform_confirmed':False,'overlay_points':False}
  cfg.pop('id',None);sid=req('/live-sources',cfg)['id'];req(f'/live-sources/{sid}/start',{})
  point=None
  for chunk in RrdReader(ROOT/'data/live-captures/go2-v54-v19/bootstrap-3.rrd').stream().to_chunks():
   if chunk.entity_path.lstrip('/')=='sensors/points':point=np.asarray(chunk.to_record_batch()['Points3D:positions'].to_pylist()[-1],dtype='<f4');break
  assert point is not None;phase['points']=len(point);large=np.tile(point,(int(np.ceil(20000/len(point))),1))[:20000]
  def states():
   seq=0;first=frames[0]['time'];duration=frames[-1]['time']-first
   while not stop.is_set():
    start=time.monotonic()
    for f in frames:
     if stop.wait(max(0,start+f['time']-first-time.monotonic())):return
     row=corrected_capture_row(f,original,cfg);row={k:row[k] for k in ['stream','source_time','clock_id','joints','signals','base_pose','transforms'] if k in row};row['sequence']=seq;row['producer_id']='saved-capture-soak';seq+=1
     try:
      at=time.perf_counter();req(f'/live-sources/{sid}/samples',row);samples_ms.append((time.perf_counter()-at)*1000)
     except Exception as e:report['errors'].append('state '+str(e));return
  def scans():
   while not stop.is_set():
    blob=(large if phase['points']==20000 else point).tobytes();url=BASE+f'/api/live-sources/{sid}/sensors/points?frame_id=utlidar_lidar&clock_id=held_scan_performance_test'
    try:
     at=time.perf_counter();request=urllib.request.Request(url,data=blob,headers={'Content-Type':'application/octet-stream'},method='POST')
     with urllib.request.urlopen(request,timeout=10) as r:r.read()
     sensor_ms.append((time.perf_counter()-at)*1000)
    except Exception as e:report['errors'].append('points '+str(e));return
    if stop.wait(.101):return
  for fn in [states,scans]:
   t=threading.Thread(target=fn,daemon=True);workers.append(t);t.start()
  with sync_playwright() as p:
   browser=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=browser.new_page(viewport={'width':1600,'height':1050});page.on('pageerror',lambda e:report['errors'].append(str(e)))
   page.goto(BASE+f'/?policy={PID}&view=live',wait_until='networkidle');page.locator('.live-rerun-host canvas').wait_for(timeout=90000);page.wait_for_function('Number(document.querySelector(".live-viewer")?.dataset.step)>20',timeout=90000)
   page.locator('.live-record-tools summary').click();page.get_by_label('저장할 실행 이름').fill('격리 검증용 선택 기록');page.get_by_role('button',name='기록 시작',exact=True).click();page.wait_for_function('document.querySelector(".live-capture-controls")?.textContent.includes("기록 중")');page.wait_for_timeout(1200);page.get_by_role('button',name='기록 종료·저장',exact=True).click();page.wait_for_function('document.querySelector(".live-capture-controls")?.textContent.includes("저장 완료")',timeout=30000);cap=req(f'/live-sources/{sid}/capture');assert cap['run_id'] and not cap['error'];saved=store.run(cap['run_id']);assert len(saved['sensor_frames'])>0;report['selected_capture']={'rows':saved['rows'],'sensors':len(saved['sensor_frames']),'dropped':cap['dropped']};report['checks'].append('Explicit UI capture saves a named run with original scalar and sensor records in an isolated Store')
   page.get_by_role('button',name='점군',exact=True).click();page.wait_for_timeout(400);c=page.context.new_cdp_session(page);c.send('Performance.enable');perf=[]
   for i in range(8):
    if i==6:phase['points']=20000
    page.wait_for_timeout(int(os.environ.get('CVR_SOAK_INTERVAL','15'))*1000)
    m={v['name']:v['value'] for v in c.send('Performance.getMetrics')['metrics']};status=req(f'/live-sources/{sid}')['status'];perf.append({'elapsed_s':int(os.environ.get('CVR_SOAK_INTERVAL','15'))*(i+1),'points_per_frame':phase['points'],'heap_mib':m['JSHeapUsedSize']/1024**2,'tick':status['tick'],'packet_mib':status['packet_bytes']/1024**2,'sample_mib':status['sample_bytes']/1024**2,'samples':status['samples']});print('soak',perf[-1],flush=True)
   report['performance_samples']=perf;assert perf[-1]['tick']>perf[0]['tick']+int(os.environ.get('CVR_SOAK_INTERVAL','15'))*30;assert all(m['packet_mib']<=48 and m['sample_mib']<=16 for m in perf);assert page.locator('.live-rerun-host canvas').count()==1;page.screenshot(path=str(ROOT/'artifacts/v22-soak-points.png'));report['checks'].append(f"{8*int(os.environ.get('CVR_SOAK_INTERVAL','15'))}second point-view run:held real scan followed by synthetic20kpointload; buffers stay bounded and cursor continues")
   stop.set()
   for t in workers:t.join(timeout=12)
   req(f'/live-sources/{sid}/stop',{})
   page.reload(wait_until='networkidle');page.get_by_role('button',name='실행 기록',exact=True).click();page.get_by_role('tab',name='신호',exact=True).click();page.locator('select[aria-label="실행 기록"]').select_option(cap['run_id']);page.get_by_role('button',name='3D · 영상',exact=True).click();page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000);page.screenshot(path=str(ROOT/'artifacts/v22-selected-capture-replay.png'));report['checks'].append('Saved selected capture reopens as an actual recorded3D run')
   page.get_by_role('button',name='기록 추가',exact=True).click();page.get_by_text('자료 백업 · 표시 캐시 관리',exact=True).click()
   with page.expect_download(timeout=120000) as dl:page.get_by_role('button',name='전체 자료 백업',exact=True).click()
   backup=temp/'download.cvr.zip';dl.value.save_as(backup);restored=restore_backup(backup,temp/'restored');assert restored.table(cap['run_id']).to_pydict()==store.table(cap['run_id']).to_pydict();report['checks'].append('UI full backup downloads and restores to a new folder with the identical captured trace');browser.close()
  report['state_post_ms']={'count':len(samples_ms),'p50':float(np.percentile(samples_ms,50)),'p95':float(np.percentile(samples_ms,95)),'max':max(samples_ms)};report['sensor_post_ms']={'count':len(sensor_ms),'p95':float(np.percentile(sensor_ms,95))};assert not report['errors'],report['errors'];report['status']='passed'
 except Exception as e:report.update(status='failed',failure=str(e));raise
 finally:
  stop.set()
  for t in workers:t.join(timeout=12)
  server.terminate()
  try:server.wait(timeout=15)
  except subprocess.TimeoutExpired:server.kill();server.wait()
  log.close();(ROOT/'artifacts/v22-soak.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
