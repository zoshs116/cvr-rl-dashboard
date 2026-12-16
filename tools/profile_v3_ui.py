from playwright.sync_api import sync_playwright
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
measure='''async()=>{const t=[];const start=performance.now();await new Promise(resolve=>{function f(ts){t.push(ts);if(ts-start>1600)resolve();else requestAnimationFrame(f)}requestAnimationFrame(f)});return {count:t.length,elapsed:t.at(-1)-start,first:t[0]-start,rate:(t.length-1)*1000/(t.at(-1)-t[0]),visibility:document.visibilityState}}'''
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1050});r={}
 r['blank']=page.evaluate(measure)
 page.goto('http://127.0.0.1:8765',wait_until='networkidle');r['model']=page.evaluate(measure)
 page.get_by_role('navigation').get_by_role('button',name='실행 기록',exact=True).click();page.get_by_role('button',name='3D · 영상',exact=True).click();page.get_by_role('button',name='3D 자세 열기').click();page.locator('.sensor-viewport canvas').wait_for(timeout=90000);page.wait_for_timeout(2500);page.evaluate('scrollTo(0,320)');page.get_by_label('에피소드 시간축').fill('450');page.wait_for_timeout(1000);r['3d']=page.evaluate(measure)
 page.get_by_role('button',name='기록 재생',exact=True).click();page.wait_for_timeout(1200);page.get_by_role('button',name='재생 정지',exact=True).click();r['play_step_after_1_2s']=page.get_by_label('step 직접 입력').input_value();r['postplay']=page.evaluate(measure);page.screenshot(path=str(ROOT/'artifacts/v3-gpu-profile.png'));b.close();print(json.dumps(r,indent=2))
