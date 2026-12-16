from pathlib import Path
import json,time
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];BASE='http://127.0.0.1:8765';PID='980ed06683089e9991c6'
report={'errors':[],'api_errors':[],'requests':[]}
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1050});page.on('pageerror',lambda e:report['errors'].append(str(e)));page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None);page.on('request',lambda r:report['requests'].append(r.url) if '/robot/' in r.url else None)
 try:
  page.goto(BASE+f'/?policy={PID}&view=signals',wait_until='networkidle');page.get_by_role('button',name='3D · 영상',exact=True).click();page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.locator('.robot-viewer .viewer-loading').wait_for(state='hidden',timeout=90000);page.wait_for_function('document.querySelector(".robot-viewer")?.dataset.viewMode==="robot"',timeout=30000);page.wait_for_timeout(500);page.screenshot(path=str(ROOT/'artifacts/v21-first-recorded.png'))
  for mode,label in [('points','점군'),('coordinates','센서 좌표'),('combined','로봇 + 센서'),('robot','로봇 자세')]:
   page.get_by_role('button',name=label,exact=True).click();page.wait_for_function('(m)=>document.querySelector(".robot-viewer")?.dataset.viewMode===m',arg=mode,timeout=30000);page.wait_for_timeout(400);page.screenshot(path=str(ROOT/f'artifacts/v21-first-{mode}.png'));print(mode,flush=True)
  page.get_by_role('button',name='확대해서 분석',exact=True).click();page.wait_for_timeout(500);page.screenshot(path=str(ROOT/'artifacts/v21-first-expanded.png'));report['visible_text']=page.locator('.recorded-scene-note').inner_text();report['status']='passed'
 except Exception as e:
  report.update(status='failed',failure=str(e));page.screenshot(path=str(ROOT/'artifacts/v21-inspect-failure.png'));raise
 finally:
  (ROOT/'artifacts/v21-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));b.close()
