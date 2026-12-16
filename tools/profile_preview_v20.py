"""Find remaining browser stalls and verify a real mesh click, using offline preview."""
from pathlib import Path
import json,io,time
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];report={'scope':'saved-data preview only','errors':[]}
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1050});page.on('pageerror',lambda e:report['errors'].append(str(e)))
 try:
  page.goto('http://127.0.0.1:8765/?policy=980ed06683089e9991c6&view=live&preview=1',wait_until='networkidle');page.locator('.live-rerun-host canvas').wait_for(timeout=90000);page.wait_for_function('Number(document.querySelector(".live-viewer")?.dataset.step)>10');page.locator('select[aria-label="실시간 확인 부위"]:visible').select_option('FR_calf_joint');expect(page.locator('.live-viewer')).to_have_attribute('data-highlight-joint','FR_calf_joint');page.get_by_role('button',name='로봇 자세',exact=True).click();page.get_by_role('button',name='화면 정지',exact=True).click();page.wait_for_timeout(150)
  canvas=page.locator('.live-rerun-host canvas');im=np.array(Image.open(io.BytesIO(canvas.screenshot())).convert('RGB')).astype(int);mask=(im.max(2)-im.min(2)<10)&(im.min(2)>90)&(im.max(2)<225);mask[:60]=False;mask[-30:]=False
  candidates=[]
  for y in range(60,im.shape[0]-40,10):
   for x in range(10,im.shape[1]-20,10):candidates.append((int(mask[y:y+10,x:x+10].sum()),x+5,y+5))
  found=None
  for count,x,y in sorted(candidates,reverse=True)[:16]:
   if count<35:continue
   box=canvas.bounding_box();page.mouse.click(box['x']+x,box['y']+y);page.wait_for_timeout(160);value=page.locator('select[aria-label="실시간 확인 부위"]:visible').input_value()
   if value and value!='FR_calf_joint':found=value;break
  assert found,'Mesh click did not select another part';expect(page.locator('.live-viewer')).to_have_attribute('data-highlight-joint',found);report['mesh_click']={'selected':found,'actual_canvas_click':True};page.screenshot(path=str(ROOT/'artifacts/v20-mesh-click.png'));page.get_by_role('button',name='최신 따라가기',exact=True).click()
  c=page.context.new_cdp_session(page);c.send('Performance.enable');c.send('Profiler.enable');c.send('Profiler.setSamplingInterval',{'interval':500})
  def sample(label,seconds):
   page.evaluate('''()=>{window.p20={long:[]};window.p20.o=new PerformanceObserver(l=>window.p20.long.push(...l.getEntries().map(e=>({start:e.startTime,duration:e.duration}))));window.p20.o.observe({type:'longtask',buffered:false});}''')
   now=page.evaluate('performance.now()');c.send('Profiler.start');start_metrics={m['name']:m['value'] for m in c.send('Performance.getMetrics')['metrics']};page.wait_for_timeout(int(seconds*1000));profile=c.send('Profiler.stop')['profile'];end_metrics={m['name']:m['value'] for m in c.send('Performance.getMetrics')['metrics']};tasks=page.evaluate('()=>{window.p20.o.disconnect();return window.p20.long}')
   nodes={n['id']:n for n in profile['nodes']};cost={};at=profile['startTime'];clock_offset=at-now*1000
   long_cost={}
   for sid,dt in zip(profile.get('samples',[]),profile.get('timeDeltas',[])):
    at+=dt;cost[sid]=cost.get(sid,0)+dt/1000
    if any(clock_offset+t['start']*1000<=at<=clock_offset+(t['start']+t['duration'])*1000 for t in tasks):long_cost[sid]=long_cost.get(sid,0)+dt/1000
   top=lambda values:[{'fn':nodes[k]['callFrame']['functionName'],'url':nodes[k]['callFrame'].get('url','')[-100:],'self_ms':round(v,2)} for k,v in sorted(values.items(),key=lambda x:-x[1])[:14]]
   report[label]={'duration_s':seconds,'long_tasks':tasks,'task_cpu_s':end_metrics['TaskDuration']-start_metrics['TaskDuration'],'top':top(cost),'long_task_top':top(long_cost)}
   print(label,json.dumps(report[label],ensure_ascii=False),flush=True)
  page.locator('select[aria-label="실시간 확인 부위"]:visible').select_option('FR_calf_joint');sample('after_selection',6)
  page.wait_for_timeout(1500);sample('steady',10)
  report['status']='passed';print('actual_mesh_click',found,flush=True)
 finally:(ROOT/'artifacts/v20-remaining-profile.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));b.close()
