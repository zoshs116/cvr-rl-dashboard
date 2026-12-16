"""V7 actual recorded-data UX: common workspace, multi-chart expansion and sensor roles."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts';report={'checks':[],'errors':[],'api_errors':[],'external_requests':[],'robot_rrd_requests':[],'responsive':[]}
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1000})
 page.on('pageerror',lambda e:report['errors'].append(str(e)))
 page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
 page.on('request',lambda r:report['external_requests'].append(r.url) if r.url.startswith('http') and not r.url.startswith('http://127.0.0.1:8765') else None)
 page.on('request',lambda r:report['robot_rrd_requests'].append(r.url) if '/robot/recording.rrd' in r.url else None)
 def check(s):report['checks'].append(s);print(s,flush=True)
 def area(name):
  nav=page.get_by_role('navigation',name='분석 영역')
  if nav.is_visible():nav.get_by_role('button',name=name,exact=True).click()
  else:page.get_by_role('button',name='탐색 메뉴 열기').click();page.get_by_role('dialog',name='탐색',exact=True).get_by_role('button',name=name,exact=True).click()
 def at(t,scope=page):
  clock=scope.get_by_label('기록 시각 직접 입력',exact=True);clock.fill(str(t));clock.press('Enter')
 def window(a,z,scope=page):
  scope.get_by_label('공통 구간 시작').fill(str(a));scope.get_by_label('공통 구간 종료').fill(str(z));scope.get_by_role('button',name='적용',exact=True).click()
 try:
  page.goto('http://127.0.0.1:8765',wait_until='networkidle');page.get_by_label('현재 정책',exact=True).select_option('1cdd986eacda4f199c96');area('실행 기록');page.locator('.run-analysis .chart-canvas canvas').first.wait_for();page.wait_for_timeout(200)
  report['initial_geometry']=page.locator('.run-analysis .chart-canvas').first.bounding_box();expect(page.locator('.run-analysis .scalar-card')).to_have_count(4)
  page.get_by_role('button',name='준비된 분석 항목 13종',exact=True).click();d=page.get_by_role('dialog',name='분석 주제와 필요한 신호');expect(d.locator('.topic-catalog article')).to_have_count(13);expect(d.locator('.missing-topic').first).to_contain_text('추가 기록 필요');page.screenshot(path=str(OUT/'v7-topics.png'));page.keyboard.press('Escape')
  page.get_by_label('분석 주제',exact=True).select_option('events');expect(page.locator('.run-analysis .scalar-card')).to_have_count(2);page.get_by_label('분석 주제',exact=True).select_option('tracking');page.get_by_label('분석 관절',exact=True).select_option('FR_calf_joint');expect(page.locator('.run-analysis .scalar-card')).to_have_count(3)
  expect(page.locator('.graph-reading').first).to_contain_text('파랑');expect(page.locator('.graph-reading').first).to_contain_text('주황 점선');assert page.locator('.scalar-legend .dashed-dot').first.evaluate('(e)=>getComputedStyle(e).borderTopColor')=='rgb(229, 138, 50)';at(8.4);page.get_by_role('button',name='현재를 기준점으로',exact=True).click();at(8.52);window(8.3,8.9);expect(page.locator('.exact-readout')).to_contain_text('-1.9661');expect(page.locator('.exact-readout')).to_contain_text('-1.6848');page.get_by_role('button',name='수치 비교',exact=True).click();page.get_by_label('분석 그래프 평활 계수').fill('0.6')
  page.locator('.run-analysis').evaluate('(x)=>x.dataset.persistV7="same-analysis"');page.screenshot(path=str(OUT/'v7-tracking.png'))
  page.locator('.run-analysis .scalar-card').first.get_by_role('button',name='목표와 관절 위치 그래프 확대',exact=True).click();d=page.get_by_role('dialog',name='그래프 확대 분석');expect(d.locator('.scalar-card')).to_have_count(3);page.screenshot(path=str(OUT/'v7-graphs-expanded.png'));d.get_by_role('button',name='선택 그래프만',exact=True).click();expect(d.locator('.scalar-card')).to_have_count(1);d.get_by_role('button',name='함께 보기',exact=True).click();expect(d.locator('.scalar-card')).to_have_count(3);page.keyboard.press('Escape')
  check('13-topic capability catalog; actual event/tracking groups; named joint selection; blue actual/orange dashed target; real 8.52s readout; card expansion includes all current graphs')
  page.get_by_role('button',name='3D · 영상',exact=True).click();page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.wait_for_timeout(900);window(8.3,8.9);at(8.52)
  page.locator('.robot-viewer canvas').evaluate('(c)=>c.dataset.persistV7="same-robot"');page.get_by_role('button',name='확대해서 분석',exact=True).click();d=page.get_by_role('dialog',name='3D 확대 분석')
  expect(d.locator('.run-analysis')).to_have_attribute('data-persist-v7','same-analysis');expect(d.locator('.run-analysis .scalar-card')).to_have_count(3);expect(d.get_by_label('분석 그래프 평활 계수')).to_have_value('0.6');expect(d.get_by_label('공통 구간 시작')).to_have_value('8.3');assert d.locator('canvas[data-persist-v7="same-robot"]').count()==1
  page.wait_for_timeout(180);report['expanded_geometry']={'scene':d.locator('.simulation-scene').bounding_box(),'analysis':d.locator('.simulation-analysis').bounding_box(),'plots':[d.locator('.chart-canvas').nth(i).bounding_box() for i in range(2)]}
  before=report['expanded_geometry']['analysis']['width'];d.get_by_role('button',name='그래프 넓게',exact=True).click();assert d.locator('.simulation-analysis').bounding_box()['width']>before;page.wait_for_timeout(200);page.screenshot(path=str(OUT/'v7-simulation-expanded.png'))
  d.get_by_label('확인할 부위',exact=True).select_option('__body__');expect(d.get_by_label('분석 주제',exact=True)).to_have_value('motion');expect(d.locator('.run-analysis .scalar-card')).to_have_count(4);expect(d.get_by_label('분석 그래프 평활 계수')).to_have_value('0.6')
  d.get_by_role('button',name='그래프 크게',exact=True).click();g=page.get_by_role('dialog',name='그래프 확대 분석');expect(g.locator('.scalar-card')).to_have_count(4);page.keyboard.press('Escape');expect(d).to_be_visible();expect(d.locator('.run-analysis')).to_have_attribute('data-persist-v7','same-analysis')
  d.get_by_label('기록 시각 직접 입력').fill('8.3');d.get_by_label('기록 시각 직접 입력').press('Enter');d.get_by_role('button',name='기록 재생',exact=True).click();page.wait_for_timeout(850);expect(d.get_by_role('button',name='기록 재생',exact=True)).to_be_visible();assert float(d.get_by_label('기록 시각 직접 입력').input_value())<=8.901
  page.set_viewport_size({'width':1280,'height':720});page.wait_for_timeout(200);page.screenshot(path=str(OUT/'v7-simulation-1280.png'));report['small_expanded']={'plots':d.locator('.run-analysis .scalar-card').count(),'overflow':d.evaluate('(e)=>e.scrollWidth>e.clientWidth+1')};assert not report['small_expanded']['overflow']
  page.keyboard.press('Escape');expect(page.get_by_role('button',name='확대해서 분석',exact=True)).to_be_focused();expect(page.locator('.analysis-inline-host .run-analysis')).to_have_attribute('data-persist-v7','same-analysis');expect(page.locator('.run-analysis')).to_have_count(1);expect(page.get_by_label('분석 그래프 평활 계수')).to_have_value('0.6');assert len(report['robot_rrd_requests'])==1
  check('same live DOM/workspace and Rerun canvas before/after 3D expansion; all selected graphs, range, EMA, reference preserved; wider pane; nested graph modal; bounded playback; 1280×720')
  page.set_viewport_size({'width':1600,'height':1000});page.get_by_role('tab',name='센서',exact=True).click();page.locator('.sensor-quality .quality-metrics').wait_for();page.locator('.sensor-viewport canvas').wait_for(timeout=60000);expect(page.locator('.sensor-context-explanation')).to_contain_text('273개 높이값');expect(page.locator('.sensor-context-explanation')).to_contain_text('actor 입력에도 사용')
  page.get_by_text('Point-LIO · 높이 입력 · 맵 겹치기 설명',exact=True).click();expect(page.locator('.sensor-role-cards')).to_contain_text('350개 scan');expect(page.locator('.sensor-role-cards')).to_contain_text('중앙값');expect(page.locator('.sensor-role-cards')).to_contain_text('자동으로 겹치지 않습니다');expect(page.locator('.sensor-quality')).to_contain_text('93.04')
  page.get_by_text('Point-LIO · 높이 입력 · 맵 겹치기 설명',exact=True).click();page.get_by_role('button',name='높이 값',exact=True).click();expect(page.get_by_role('img',name='고도 맵의 실제 높이 값 분포')).to_be_visible();page.wait_for_timeout(400);page.screenshot(path=str(OUT/'v7-sensors.png'))
  page.get_by_role('button',name='시뮬 지형·로봇 함께 보기',exact=True).click();expect(page.get_by_role('tab',name='신호',exact=True)).to_have_attribute('aria-selected','true');page.locator('.robot-viewer canvas').wait_for(timeout=90000);expect(page.get_by_role('heading',name='자세와 영상',exact=True)).to_be_visible();check('actor/critic terrain context, separate Point-LIO flat-floor source and median-height reference, truthful no-overlay explanation; height/validity modes; direct access to actual simulation terrain + robot')
  for width in [1600,1280,1024,768,390]:
   page.set_viewport_size({'width':width,'height':900});page.get_by_role('button',name='신호 중심',exact=True).click();page.wait_for_timeout(100);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),('signals overflow',width)
   if width==390:page.screenshot(path=str(OUT/'v7-mobile.png'))
   page.get_by_role('tab',name='센서',exact=True).click();page.wait_for_timeout(100);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),('sensor overflow',width);page.get_by_role('tab',name='신호',exact=True).click();report['responsive'].append({'width':width,'overflow':False})
  page.set_viewport_size({'width':1600,'height':1000});area('학습·평가');page.locator('.scalar-card .chart-canvas').first.wait_for();expect(page.get_by_role('tab',name='학습',exact=True)).to_have_attribute('aria-selected','true');page.get_by_role('tab',name='평가',exact=True).click();expect(page.get_by_role('heading',name='조건별 평가',exact=True)).to_be_visible()
  page.get_by_label('현재 정책',exact=True).select_option('14bab646b44ff3c58c29');area('실행 기록');page.get_by_role('tab',name='신호',exact=True).click();page.get_by_role('combobox',name='실행 기록',exact=True).select_option('2b51ed7e1d07869249fd');page.get_by_label('분석 주제',exact=True).select_option('actuation');page.locator('.scalar-card').first.wait_for();assert page.locator('.scalar-card').count()>0
  page.get_by_label('현재 정책',exact=True).select_option('beae4de0438916e5ff46');expect(page.get_by_role('heading',name='실행 기록이 없습니다',exact=True)).to_be_visible();check('responsive navigation and sensors, real telemetry actuation channels, generic empty states, learning/evaluation preserved')
  assert not report['errors'],report['errors'];assert not report['api_errors'],report['api_errors'];assert not report['external_requests'],report['external_requests'];report['status']='passed'
 except Exception as e:
  report['status']='failed';report['failure']=str(e);page.screenshot(path=str(OUT/'v7-failure.png'));raise
 finally:
  (OUT/'v7-browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));b.close()
