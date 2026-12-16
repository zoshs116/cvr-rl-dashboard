"""Read-only profile of this local UI and color patches, not robot latency/FPS."""
from pathlib import Path
import json
import statistics
import time
import urllib.request
import psutil
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
report={'method':'Local existing Go2 recording; headless Chromium hardware OpenGL; no policy/simulator/robot execution.'}
measure='''async()=>{const ts=[];const start=performance.now();await new Promise(resolve=>{const f=t=>{ts.push(t);if(t-start>=1500)resolve();else requestAnimationFrame(f)};requestAnimationFrame(f)});return {ui_raf_hz:(ts.length-1)*1000/(ts.at(-1)-ts[0]),js_heap_bytes:performance.memory?.usedJSHeapSize,warning:'rAF cadence is not measured 3D rendered FPS or robot latency'}}'''
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1050})
 page.goto('http://127.0.0.1:8765',wait_until='networkidle');page.get_by_role('navigation',name='분석 영역').get_by_role('button',name='실행 기록',exact=True).click();page.locator('.scalar-card .chart-canvas').first.wait_for()
 chart=page.locator('.scalar-card .chart-canvas').first;box=chart.bounding_box();page.mouse.click(box['x']+box['width']*.7,box['y']+box['height']*.45)
 page.wait_for_timeout(100);report['graph_click_step']=int(page.get_by_label('step 직접 입력').input_value());assert report['graph_click_step']>0
 page.get_by_role('button',name='3D · 영상',exact=True).click();page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.wait_for_timeout(2200)
 page.get_by_label('에피소드 시간축').fill('450');page.get_by_role('button',name='확대해서 분석',exact=True).click();d=page.get_by_role('dialog',name='3D 확대 분석');d.get_by_label('확인할 관절',exact=True).select_option('FR_calf_joint');page.locator('.joint-inspector .scalar-card').first.wait_for();page.wait_for_timeout(600)
 report['paused']=page.evaluate(measure);report['gpu_renderer']=page.evaluate("()=>{const gl=document.createElement('canvas').getContext('webgl2'),e=gl?.getExtension('WEBGL_debug_renderer_info');return e?gl.getParameter(e.UNMASKED_RENDERER_WEBGL):null}")
 page.get_by_role('button',name='기록 재생',exact=True).click();report['playing']=page.evaluate(measure);page.get_by_role('button',name='재생 정지',exact=True).click();report['playback_end_step']=d.get_by_label('step 직접 입력').input_value()
 page.set_viewport_size({'width':1280,'height':720});page.wait_for_timeout(150);report['short_desktop']={'inspector':d.locator('.joint-inspector').is_visible(),'play':d.get_by_role('button',name='기록 재생',exact=True).is_visible(),'overflow':d.evaluate('(e)=>e.scrollWidth>e.clientWidth+1')};assert all([report['short_desktop']['inspector'],report['short_desktop']['play'],not report['short_desktop']['overflow']])
 report['short_desktop']['first_graph']=d.locator('.joint-inspector .chart-canvas').first.bounding_box();report['short_desktop']['panel']=d.locator('.joint-inspector').bounding_box()
 page.screenshot(path=str(ROOT/'artifacts/v4-expanded-1280x720.png'))
 assert report['short_desktop']['first_graph']['y']+report['short_desktop']['first_graph']['height']<=report['short_desktop']['panel']['y']+report['short_desktop']['panel']['height'],report['short_desktop']
 page.keyboard.press('Escape');page.set_viewport_size({'width':1600,'height':1050});page.get_by_role('button',name='학습·평가',exact=True).click();page.get_by_label('그래프 평활 계수').fill('0.5');expect(page.locator('.section-foot')).to_contain_text('내보내기는 원본 값')
 report['training_smoothing_footer']='raw export wording remains accurate';b.close()

timings=[];sizes=[]
for i in range(16):
 body=json.dumps({'env':'0','episode':'0','joint':'FR_calf_joint' if i%2 else None}).encode()
 req=urllib.request.Request('http://127.0.0.1:8765/api/runs/4d474b490e73c9460d49/robot/selection',body,headers={'Content-Type':'application/json'})
 start=time.perf_counter()
 with urllib.request.urlopen(req) as response:data=response.read();assert response.status==200
 elapsed=(time.perf_counter()-start)*1000
 if i:timings.append(elapsed);sizes.append(len(data))
report['material_patch_warm']={'requests':len(timings),'p50_ms':statistics.median(timings),'p95_ms':sorted(timings)[int(len(timings)*.95)-1],'max_bytes':max(sizes),'meaning':'loopback API response only; excludes browser apply/render, network deployment, robot sensor age'}
state=json.loads((ROOT/'data/server.json').read_text());report['backend_rss_bytes']=psutil.Process(state['pid']).memory_info().rss
(ROOT/'artifacts/v4-ui-profile.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
