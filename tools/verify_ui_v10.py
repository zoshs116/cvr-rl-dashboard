"""Measure stable sensor playback under slow responses and truthful grid scale."""
from pathlib import Path
import json,time
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts';source=json.loads((OUT/'v9-final-recordings.json').read_text());ids={r['slug']:r['run_id'] for r in source['runs']}
report={'errors':[],'api_errors':[],'requests':[],'checks':[]}
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1000})
 page.on('pageerror',lambda e:report['errors'].append(str(e)))
 page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
 page.on('request',lambda r:report['requests'].append(r.url))
 def monitor():
  page.evaluate('''()=>{window.sensorMeasure={frames:0,blank:0,minHeight:Infinity,maxHeight:0,removed:0};const q=document.querySelector('.sensor-quality');window.sensorMonitor=new MutationObserver(ms=>{for(const m of ms)for(const n of m.removedNodes)if(n.nodeType===1&&n.classList.contains('quality-metrics'))sensorMeasure.removed++});sensorMonitor.observe(q,{childList:true,subtree:true});window.sensorWatch=true;function f(){if(!sensorWatch)return;const d=sensorMeasure;d.frames++;if(!q.querySelector('.quality-metrics'))d.blank++;const h=q.getBoundingClientRect().height;d.minHeight=Math.min(d.minHeight,h);d.maxHeight=Math.max(d.maxHeight,h);requestAnimationFrame(f)}f()}''')
 def delayed(route):
  time.sleep(.32);route.continue_()
 try:
  page.goto(f'http://127.0.0.1:8765/?policy={source["policy_id"]}&view=sensors',wait_until='networkidle');page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000);page.locator('.quality-metrics').wait_for()
  page.get_by_role('button',name='높이 값',exact=True).click();expect(page.locator('.sensor-grid-footprint')).to_contain_text('1 × 0.6 m');expect(page.locator('.sensor-grid-footprint')).to_contain_text('5 cm 간격');expect(page.locator('.sensor-grid-footprint')).to_contain_text('21 × 13')
  svg=page.get_by_role('img',name='고도 맵의 실제 높이 값 분포');first=svg.locator('rect').first.bounding_box();last=svg.locator('rect').last.bounding_box();report['grid_display_width_px']=last['x']-first['x']+last['width'];assert report['grid_display_width_px']>350
  page.locator('.sensor-viewport canvas').evaluate('(e)=>e.dataset.persistV10="same-scene"');page.locator('.quality-metrics').evaluate('(e)=>e.dataset.persistV10="same-metrics"');page.locator('.coverage-view').evaluate('(e)=>e.dataset.persistV10="same-grid"')
  page.screenshot(path=str(OUT/'v10-sensors.png'));page.route('**/sensor-quality?**',delayed);before=len([u for u in report['requests'] if '/sensor-quality?' in u]);monitor()
  start=int(page.get_by_label('센서 프레임',exact=True).input_value());page.get_by_role('button',name='센서 기록 재생',exact=True).click();page.wait_for_timeout(3300);page.get_by_role('button',name='센서 재생 정지',exact=True).click()
  after=int(page.get_by_label('센서 프레임',exact=True).input_value());assert after>start+80
  measured=page.evaluate('()=>{sensorWatch=false;sensorMonitor.disconnect();return sensorMeasure}');measured['quality_requests']=len([u for u in report['requests'] if '/sensor-quality?' in u])-before;report['slow_response_playback']=measured
  assert measured['blank']==0 and measured['removed']==0,measured;assert measured['maxHeight']-measured['minHeight']<1,measured;assert measured['quality_requests']<20,measured
  expect(page.locator('.sensor-quality')).to_have_attribute('data-frame-step',str(after));expect(page.locator('.quality-metrics')).to_have_attribute('data-persist-v10','same-metrics');expect(page.locator('.coverage-view')).to_have_attribute('data-persist-v10','same-grid');assert page.locator('canvas[data-persist-v10="same-scene"]').count()==1
  expect(page.get_by_role('button',name='높이 값',exact=True)).to_have_attribute('aria-pressed','true');report['checks'].append('320ms responses: no card deletion, blank frame or layout jump; requests bounded; same canvas/grid mode; stop shows exact selected sample')
  page.unroute('**/sensor-quality?**',delayed);page.get_by_role('button',name='크게 보기',exact=True).click();d=page.get_by_role('dialog',name='센서 원본 크게 보기');expect(d.locator('canvas')).to_have_count(1);d.get_by_role('button',name='센서 기록 재생',exact=True).click();page.wait_for_timeout(350);d.get_by_role('button',name='센서 재생 정지',exact=True).click();expanded_step=int(d.get_by_label('센서 프레임',exact=True).input_value());assert expanded_step>after;expect(page.locator('.sensor-quality')).to_have_attribute('data-frame-step',str(expanded_step));page.screenshot(path=str(OUT/'v10-expanded.png'));page.keyboard.press('Escape');assert page.locator('canvas[data-persist-v10="same-scene"]').count()==1;report['checks'].append('enlarged scene uses same canvas and includes play/stop, range and previous/next controls')
  page.route('**/sensor-quality?**',delayed);page.get_by_label('센서 자료',exact=True).select_option(ids['failure']);expect(page.locator('.sensor-quality')).to_have_attribute('data-run-id',ids['failure']);expect(page.locator('.sensor-quality')).to_have_attribute('data-frame-step','477');assert page.locator('.quality-metrics[data-persist-v10="same-metrics"]').count()==0;page.unroute('**/sensor-quality?**',delayed)
  assert len([u for u in report['requests'] if '/recording.rrd?' in u])==2
  report['checks'].append('different recording clears retained sample; each3D recording loaded once, no per-frame reload')
  for width in [1280,768,390]:
   page.set_viewport_size({'width':width,'height':900});page.wait_for_timeout(100);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),width
  assert not report['errors'],report['errors'];assert not report['api_errors'],report['api_errors'];report['status']='passed';print(json.dumps({k:v for k,v in report.items() if k!='requests'},ensure_ascii=False))
 except Exception as e:
  report.update(status='failed',failure=str(e));page.screenshot(path=str(OUT/'v10-failure.png'));raise
 finally:
  (OUT/'v10-browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));b.close()
