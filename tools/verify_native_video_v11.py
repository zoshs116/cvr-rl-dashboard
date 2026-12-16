"""Native video controls must finish and synchronize the final source sample."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];manifest=json.loads((ROOT/'artifacts/v11-final-recordings.json').read_text());results=[]
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1500,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 try:
  page.goto('http://127.0.0.1:8765/?policy='+manifest['policy_id']+'&view=signals',wait_until='networkidle')
  for run in manifest['runs']:
   page.get_by_role('combobox',name='실행 기록',exact=True).select_option(run['run_id']);page.get_by_role('button',name='3D · 영상',exact=True).click();page.wait_for_function('document.querySelector("video")?.readyState>=2');video=page.locator('video');duration=video.evaluate('(v)=>v.duration');video.evaluate('(v)=>v.play()');page.wait_for_timeout(int((duration+1)*1000))
   expect(page.get_by_label('step 직접 입력',exact=True)).to_have_value(str(run['window_steps'][-1]));status=video.evaluate('(v)=>({current_time:v.currentTime,duration:v.duration,paused:v.paused,ended:v.ended})');assert status['ended'] and status['paused'] and abs(status['current_time']-duration)<.03
   status.update(slug=run['slug'],selected_step=int(page.get_by_label('step 직접 입력',exact=True).input_value()),expected_step=run['window_steps'][-1]);results.append(status)
  assert not errors,errors;print(json.dumps(results))
 finally:
  (ROOT/'artifacts/v11-native-video-playback.json').write_text(json.dumps({'runs':results,'errors':errors,'status':'passed' if len(results)==2 and not errors else 'failed'},indent=2));b.close()
