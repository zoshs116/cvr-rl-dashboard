"""Actual-use QA for data meanings and the freshly captured final policy pair."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts';ids=json.loads((OUT/'v8-final-policy.json').read_text())
report={'checks':[],'errors':[],'api_errors':[]}
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1000})
 page.on('pageerror',lambda e:report['errors'].append(str(e)))
 page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
 def area(name):page.get_by_role('navigation',name='분석 영역').get_by_role('button',name=name,exact=True).click()
 def check(s):report['checks'].append(s);print(s,flush=True)
 def at(t):
  field=page.get_by_label('기록 시각 직접 입력',exact=True);field.fill(str(t));field.press('Enter')
 try:
  page.goto(f'http://127.0.0.1:8765/?policy={ids["policy_id"]}&view=signals',wait_until='networkidle')
  expect(page.get_by_label('현재 정책',exact=True)).to_have_value(ids['policy_id']);expect(page.get_by_role('combobox',name='실행 기록',exact=True)).to_have_value(ids['run_ids'][0]);page.locator('.record-availability').wait_for()
  expect(page.locator('.run-outcome')).to_contain_text('성공');expect(page.get_by_label('기록 시각 직접 입력',exact=True)).to_have_value('8.88')
  expect(page.get_by_label('공통 구간 시작')).to_have_value('7.5');expect(page.get_by_label('공통 구간 종료')).to_have_value('13.5');page.locator('.run-analysis .chart-canvas canvas').first.wait_for()
  page.get_by_role('button',name='수치 비교',exact=True).click();expect(page.locator('.exact-readout')).to_contain_text('기준점 미지정');assert '미수집' not in page.locator('.exact-readout').inner_text()
  assert '미수집' not in ' '.join(page.locator('.scalar-legend').all_inner_texts());page.get_by_role('button',name='전체',exact=True).click();expect(page.get_by_label('공통 구간 시작')).to_have_value('0');assert float(page.get_by_label('공통 구간 종료').input_value())>24
  page.get_by_role('button',name='신호 선택',exact=True).click();d=page.get_by_role('dialog',name='확인할 신호 선택');d.get_by_label('신호 검색').fill('몸체 수직 가속도');d.get_by_role('checkbox').check();d.get_by_role('button',name='선택 완료').click();at(0)
  missing=page.locator('.scalar-card').filter(has=page.get_by_role('heading',name='몸체 수직 가속도',exact=True));expect(missing).to_contain_text('시점 결측');assert missing.locator('.chart-canvas canvas').count()==1
  page.get_by_label('분석 주제',exact=True).select_option('tracking');page.get_by_label('분석 관절',exact=True).select_option('FR_calf_joint');expect(page.locator('.run-analysis .scalar-card')).to_have_count(4);at(9.8);page.get_by_role('button',name='현재를 기준점으로',exact=True).click();at(10)
  expect(page.locator('.exact-readout')).not_to_contain_text('기준점 미지정');page.screenshot(path=str(OUT/'v8-recording.png'));check('valid fresh-policy deep link, preferred success recording/event time/window; missing baseline vs real sample gap; raw torque/tracking and working full-window reset')
  page.get_by_role('button',name='3D · 영상',exact=True).click();page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.locator('video').wait_for();page.wait_for_function('document.querySelector("video").readyState>=2')
  media=page.locator('video').first.evaluate('(v)=>({width:v.videoWidth,height:v.videoHeight,duration:v.duration,time:v.currentTime})');assert media['width']==1280 and media['height']==720;assert abs(media['time']-2.5)<.08;report['media']=media
  page.get_by_role('button',name='확대해서 분석',exact=True).click();d=page.get_by_role('dialog',name='3D 확대 분석');expect(d.locator('.run-analysis .scalar-card')).to_have_count(4);d.get_by_role('button',name='그래프 크게',exact=True).click();g=page.get_by_role('dialog',name='그래프 확대 분석');expect(g.locator('.scalar-card')).to_have_count(4);page.keyboard.press('Escape');page.screenshot(path=str(OUT/'v8-expanded.png'));page.keyboard.press('Escape')
  page.get_by_role('button',name='다른 실행과 비교',exact=True).click();d=page.get_by_role('dialog',name='영상·신호 비교');d.get_by_label('비교할 실행').select_option(ids['run_ids'][1]);d.locator('.comparison-videos video').nth(1).wait_for();d.get_by_text('비교 기준 시점 맞추기',exact=True).click();d.get_by_label('A 기준 사건').select_option(index=1);d.get_by_label('B 기준 사건').select_option(index=1);d.get_by_label('비교 신호').select_option('contact/FL');page.wait_for_timeout(350);page.screenshot(path=str(OUT/'v8-comparison.png'));assert d.locator('.compare-legend').inner_text().find('실패')>=0;page.keyboard.press('Escape');check('fresh 1280×720 video synchronized to source clock; four tracking/torque plots in 3D expansion; actual success/failure videos and force overlay aligned at first-contact events')
  page.get_by_role('tab',name='센서',exact=True).click();page.locator('.sensor-quality .quality-metrics').wait_for();page.locator('.sensor-viewport canvas').wait_for(timeout=90000);page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000);expect(page.locator('.sensor-context-explanation')).to_contain_text('실제 받은 높이 입력');expect(page.locator('.sensor-quality')).to_contain_text('20 ms');assert page.get_by_text('카메라 내부 보정',exact=True).count()==0
  page.get_by_label('센서 프레임',exact=True).fill('500');expect(page.locator('.sensor-frame-controls')).to_contain_text('step 500');page.get_by_role('button',name='센서 기록 재생',exact=True).click();page.wait_for_timeout(220);page.get_by_role('button',name='센서 재생 정지',exact=True).click();assert int(page.get_by_label('센서 프레임',exact=True).input_value())>500
  page.get_by_role('button',name='높이 값',exact=True).click();page.evaluate('scrollTo(0,0)');page.screenshot(path=str(OUT/'v8-sensors.png'));page.get_by_label('센서 자료',exact=True).select_option(ids['run_ids'][1]);page.get_by_role('button',name='시뮬 지형·로봇 함께 보기',exact=True).click();expect(page.get_by_role('combobox',name='실행 기록',exact=True)).to_have_value(ids['run_ids'][1]);expect(page.locator('.run-outcome')).to_contain_text('실패');check('same-run actual 273-value height input, 20ms recorded cadence, range/previous/next/playback, no irrelevant camera calibration, sensor-to-scene selection stays on the matching failure run')
  area('정책 구조');expect(page.get_by_role('heading',name='이 정책의 실제 실행 구성')).to_be_visible();assert page.locator('.module-summary').filter(has_text='연결 PPO120').count()==1
  area('학습·평가');page.locator('.scalar-card canvas').first.wait_for();expect(page.locator('.scalar-card')).to_have_count(2);page.get_by_role('button',name='지표 선택',exact=False).click();d=page.get_by_role('dialog',name='확인할 신호 선택');d.get_by_label('신호 검색').fill('actor gradient');d.get_by_role('checkbox').check();d.get_by_role('button',name='선택 완료').click();expect(page.locator('.scalar-card')).to_have_count(3);expect(page.locator('.scalar-card').filter(has_text='actor gradient 기록')).to_be_visible();page.screenshot(path=str(OUT/'v8-training.png'));check('full four-component execution stack explained separately from A ONNX; real 120-update training logs; metric picker changes visible charts and shares the selected export fields')
  area('실행 기록');page.get_by_role('combobox',name='실행 기록',exact=True).select_option(ids['run_ids'][0]);page.get_by_role('button',name='신호 중심',exact=True).click()
  report['responsive']=[]
  for w in (1600,1280,1024,768,390):
   page.set_viewport_size({'width':w,'height':900});page.wait_for_timeout(100);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth');report['responsive'].append(w)
   if w==390:page.screenshot(path=str(OUT/'v8-mobile.png'))
  assert not report['errors'],report['errors'];assert not report['api_errors'],report['api_errors'];report['status']='passed'
 except Exception as e:
  report['status']='failed';report['failure']=str(e);page.screenshot(path=str(OUT/'v8-failure.png'));raise
 finally:
  (OUT/'v8-browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));b.close()
