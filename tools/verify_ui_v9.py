"""Verify the requested one-drop pair,7895 capture style and sensor world scene."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts';manifest=json.loads((OUT/'v9-final-recordings.json').read_text());pid=manifest['policy_id'];ids={r['slug']:r['run_id'] for r in manifest['runs']}
report={'checks':[],'errors':[],'api_errors':[],'external_requests':[]}
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1000})
 page.on('pageerror',lambda e:report['errors'].append(str(e)))
 page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
 page.on('request',lambda r:report['external_requests'].append(r.url) if r.url.startswith('http') and not r.url.startswith('http://127.0.0.1:8765') else None)
 def check(s):report['checks'].append(s);print(s,flush=True)
 def at(t):
  f=page.get_by_label('기록 시각 직접 입력',exact=True);f.fill(str(t));f.press('Enter')
 def scene_ready():
  page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.locator('.robot-viewer .viewer-loading').wait_for(state='hidden',timeout=90000)
 try:
  page.goto(f'http://127.0.0.1:8765/?policy={pid}&view=signals',wait_until='networkidle')
  expect(page.get_by_role('combobox',name='실행 기록',exact=True)).to_have_value(ids['success']);expect(page.locator('.run-outcome')).to_contain_text('7cm 한 단 순차 하강');expect(page.get_by_role('combobox',name='실행 기록',exact=True).locator('option')).to_have_count(3)
  expect(page.get_by_label('기록 시각 직접 입력',exact=True)).to_have_value('9.28');page.get_by_role('button',name='3D · 영상',exact=True).click();scene_ready()
  at(9.4);page.wait_for_function('document.querySelector("video").readyState>=2');page.wait_for_timeout(150)
  normal=page.locator('video').first.evaluate('(v)=>({w:v.videoWidth,h:v.videoHeight,t:v.currentTime,d:v.duration})');assert normal['w']==1280 and normal['h']==720 and abs(normal['t']-.92)<.05;report['normal']=normal;page.screenshot(path=str(OUT/'v9-success.png'))
  sel=page.get_by_label('MuJoCo 영상 선택',exact=True);assert sel.locator('option').count()==2;sel.select_option(index=1);page.wait_for_function('document.querySelector("video").readyState>=2');page.wait_for_timeout(150)
  slow=page.locator('video').first.evaluate('(v)=>({t:v.currentTime,d:v.duration})');assert abs(slow['t']-1.84)<.06;expect(page.get_by_label('기록 시각 직접 입력',exact=True)).to_have_value('9.4');report['slow']=slow
  sel.select_option(index=0);page.get_by_role('button',name='확대해서 분석',exact=True).click();d=page.get_by_role('dialog',name='3D 확대 분석');d.get_by_label('확인할 부위').select_option('FR_calf_joint');expect(d.locator('.run-analysis .scalar-card')).to_have_count(4);page.keyboard.press('Escape');check('replaced two entries with actual one-drop pair;1280×720 white-map real-time and0.5x source-clock alignment; same selected pose/torque graphs in3D')
  page.get_by_role('tab',name='센서',exact=True).click();page.locator('.sensor-quality .quality-metrics').wait_for();page.locator('.sensor-viewport canvas').wait_for(timeout=90000);page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000)
  expect(page.locator('.sensor-context-explanation')).to_contain_text('같은 맵·로봇');expect(page.locator('.sensor-summary')).to_contain_text('세계 좌표');expect(page.locator('.sensor-quality')).to_contain_text('20 ms')
  page.get_by_label('센서 프레임',exact=True).fill('470');page.get_by_role('button',name='높이 값',exact=True).click();page.evaluate('scrollTo(0,0)');page.wait_for_timeout(300);page.screenshot(path=str(OUT/'v9-sensor-overlay-success.png'))
  page.get_by_role('button',name='크게 보기',exact=True).click();d=page.get_by_role('dialog',name='센서 원본 크게 보기');expect(d.locator('canvas')).to_have_count(1);page.wait_for_timeout(200);page.screenshot(path=str(OUT/'v9-sensor-expanded.png'));page.keyboard.press('Escape')
  page.get_by_role('button',name='센서 기록 재생',exact=True).click();page.wait_for_timeout(220);page.get_by_role('button',name='센서 재생 정지',exact=True).click();assert int(page.get_by_label('센서 프레임',exact=True).input_value())>470
  page.get_by_label('센서 자료',exact=True).select_option(ids['failure']);page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000);page.get_by_label('센서 프레임',exact=True).fill('626');page.evaluate('scrollTo(0,0)');page.wait_for_timeout(300);page.screenshot(path=str(OUT/'v9-sensor-overlay-failure.png'))
  page.get_by_role('button',name='자세·영상으로 이동',exact=True).click();expect(page.get_by_role('combobox',name='실행 기록',exact=True)).to_have_value(ids['failure']);scene_ready();expect(page.locator('.run-outcome')).to_contain_text('지지 실패·자세 이탈');at(12.52);page.wait_for_function('document.querySelector("video").readyState>=2');page.wait_for_timeout(150);page.screenshot(path=str(OUT/'v9-failure.png'));check('sensor scene includes same map and Go2 URDF with actual world-aligned input; replay, expansion and failure selection keep the same source clock')
  page.get_by_role('button',name='다른 실행과 비교',exact=True).click();d=page.get_by_role('dialog',name='영상·신호 비교');d.get_by_label('비교할 실행').select_option(ids['success']);expect(d.locator('.comparison-videos video')).to_have_count(2);d.get_by_text('비교 기준 시점 맞추기',exact=True).click();d.get_by_label('A 기준 사건').select_option(index=1);d.get_by_label('B 기준 사건').select_option(index=1);d.get_by_label('비교 신호').select_option('contact/FR');page.wait_for_timeout(300);page.screenshot(path=str(OUT/'v9-comparison.png'));page.keyboard.press('Escape');check('same-model one-drop success/failure movies and real contact force compare at their own first-contact events')
  page.get_by_role('navigation',name='분석 영역').get_by_role('button',name='학습·평가',exact=True).click();page.locator('.scalar-card canvas').first.wait_for();expect(page.locator('.context-summary')).to_contain_text('120');check('existing final policy training120 updates retained')
  report['responsive']=[]
  for width in [1600,1280,1024,768,390]:
   page.set_viewport_size({'width':width,'height':900});page.wait_for_timeout(100);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth');report['responsive'].append(width)
  assert not report['errors'],report['errors'];assert not report['api_errors'],report['api_errors'];assert not report['external_requests'],report['external_requests'];report['status']='passed'
 except Exception as e:
  report['status']='failed';report['failure']=str(e);page.screenshot(path=str(OUT/'v9-browser-failure.png'));raise
 finally:
  (OUT/'v9-browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));b.close()
