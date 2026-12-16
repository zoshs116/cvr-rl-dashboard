"""Inspect/profiling the user-accessible saved-data preview; no robot connection."""
from pathlib import Path
import json,time
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
URL='http://127.0.0.1:8765/?policy=980ed06683089e9991c6&view=live&page=65d94dfe760647a2b9b2&preview=1'
report={'errors':[],'api_errors':[],'scope':'same live renderer; saved synchronous simulation states50Hz/raycast5Hz; no physical robot'}
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1050});page.on('pageerror',lambda e:report['errors'].append(str(e)));page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
 try:
  page.goto(URL,wait_until='networkidle');page.locator('.live-rerun-host canvas').wait_for(timeout=90000);page.wait_for_function('Number(document.querySelector(".live-viewer")?.dataset.step)>30',timeout=90000)
  page.locator('select[aria-label="실시간 확인 부위"]:visible').select_option('FR_calf_joint');expect(page.locator('.live-viewer')).to_have_attribute('data-highlight-joint','FR_calf_joint',timeout=30000)
  page.get_by_role('button',name='로봇 자세',exact=True).click();page.get_by_role('button',name='화면 맞춤',exact=True).click();page.wait_for_timeout(500);page.screenshot(path=str(ROOT/'artifacts/v20-before.png'))
  report['layout']={selector:page.locator(selector).first.bounding_box() for selector in ['.live-context','.live-preview-context','.live-summary','.live-controls','.live-scene','.live-analysis-layout>aside']}
  page.evaluate('''()=>{window.v20={long:[],raf:[],cursors:0};const d=window.v20;d.o=new PerformanceObserver(l=>d.long.push(...l.getEntries().map(e=>({start:e.startTime,duration:e.duration}))));d.o.observe({type:'longtask',buffered:false});let last=performance.now();function tick(t){d.raf.push(t-last);last=t;d.frame=requestAnimationFrame(tick)}d.frame=requestAnimationFrame(tick);d.m=new MutationObserver(l=>d.cursors+=l.length);d.m.observe(document.querySelector('.live-viewer'),{attributes:true,attributeFilter:['data-step']});}''')
  c=page.context.new_cdp_session(page);c.send('Performance.enable');c.send('Profiler.enable');c.send('Profiler.setSamplingInterval',{'interval':1000});a={v['name']:v['value'] for v in c.send('Performance.getMetrics')['metrics']};c.send('Profiler.start');page.wait_for_timeout(6000);profile=c.send('Profiler.stop')['profile'];metrics={v['name']:v['value'] for v in c.send('Performance.getMetrics')['metrics']}
  perf=page.evaluate('''()=>{const d=window.v20;d.o.disconnect();d.m.disconnect();cancelAnimationFrame(d.frame);return {raf_samples:d.raf.length,max_raf_gap_ms:Math.max(...d.raf),long_tasks:d.long,displayed_cursor_updates:d.cursors}}''');perf.update(task_cpu_s=metrics['TaskDuration']-a['TaskDuration'],script_cpu_s=metrics['ScriptDuration']-a['ScriptDuration'],heap_mb=metrics['JSHeapUsedSize']/1024**2)
  nodes={n['id']:n for n in profile['nodes']};cost={}
  for sample,delta in zip(profile.get('samples',[]),profile.get('timeDeltas',[])):cost[sample]=cost.get(sample,0)+delta/1000
  perf['profile_top']=[{'function':nodes[k]['callFrame']['functionName'],'url':nodes[k]['callFrame'].get('url','')[-110:],'self_ms':round(v,2)} for k,v in sorted(cost.items(),key=lambda x:-x[1])[:25]]
  report['performance']=perf
  (ROOT/'artifacts/v20-cpu-profile.json').write_text(json.dumps(profile))
  page.get_by_role('button',name='확대해서 분석',exact=True).click();page.wait_for_timeout(500);page.screenshot(path=str(ROOT/'artifacts/v20-expanded-before.png'));page.keyboard.press('Escape')
  for label in ['점군','센서 좌표','로봇 + 센서']:
   page.get_by_role('button',name=label,exact=True).click();page.wait_for_timeout(400);page.screenshot(path=str(ROOT/f'artifacts/v20-before-{label}.png'))
  report['status']='inspected';print(json.dumps(report,ensure_ascii=False,indent=2))
 finally:(ROOT/'artifacts/v20-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));b.close()
