"""Recorded-data user journeys. Does not execute a policy, simulator or robot."""
from pathlib import Path
import csv,io,json
from PIL import Image
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts'
report={'checks':[],'errors':[],'api_errors':[],'external_requests':[],'robot_rrd_requests':[],'responsive':[]}
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1280,'height':720})
 page.on('pageerror',lambda e:report['errors'].append(str(e)))
 page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
 page.on('request',lambda r:report['external_requests'].append(r.url) if r.url.startswith('http') and not r.url.startswith('http://127.0.0.1:8765') else None)
 page.on('request',lambda r:report['robot_rrd_requests'].append(r.url) if '/robot/recording.rrd' in r.url else None)
 def check(s):report['checks'].append(s);print(s,flush=True)
 def area(name):
  nav=page.get_by_role('navigation',name='분석 영역')
  if nav.is_visible():nav.get_by_role('button',name=name,exact=True).click()
  else:
   page.get_by_role('button',name='탐색 메뉴 열기').click();page.get_by_role('dialog',name='탐색',exact=True).get_by_role('button',name=name,exact=True).click()
 def tab(name):page.get_by_role('tab',name=name,exact=True).click()
 def at(t):
  clock=page.get_by_label('기록 시각 직접 입력',exact=True);clock.fill(str(t));clock.press('Enter')
 def window(a,b):
  page.get_by_label('공통 구간 시작').fill(str(a));page.get_by_label('공통 구간 종료').fill(str(b));page.get_by_role('button',name='적용',exact=True).click()
 def ranges():return page.locator('.run-analysis .chart-canvas').evaluate_all('(xs)=>xs.map(x=>[Number(x.dataset.rangeStart),Number(x.dataset.rangeEnd)])')
 try:
  page.goto('http://127.0.0.1:8765',wait_until='networkidle');page.get_by_label('현재 정책',exact=True).select_option('1cdd986eacda4f199c96')
  expect(page.locator('.overview-flow-item')).to_have_count(5);assert page.locator('main pre,main code').count()==0
  area('실행 기록');page.locator('.run-analysis .chart-canvas canvas').first.wait_for();page.wait_for_timeout(200)
  report['initial_geometry']=page.locator('.run-analysis .chart-canvas').first.bounding_box();assert report['initial_geometry']['y']<470
  expect(page.locator('.run-analysis .scalar-card')).to_have_count(4);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth')
  assert page.locator('.topbar .view-tabs').count()==1;page.screenshot(path=str(OUT/'v6-signals-1280.png'))
  check('compact first screen: plot visible at 1280×720, four actual signals, question-based entry, no duplicate policy hero')
  page.get_by_role('button',name='접촉·지지',exact=True).click();expect(page.locator('.run-analysis .scalar-card')).to_have_count(2)
  at(8.4);page.get_by_role('button',name='현재를 기준점으로',exact=True).click();at(8.58);window(8.4,8.58)
  expect(page.locator('.exact-readout')).to_contain_text('260.0917');expect(page.locator('.exact-readout')).to_contain_text('126.8771');expect(page.locator('.exact-readout')).to_contain_text('0.701')
  expect(page.locator('.exact-readout')).to_contain_text('10개 원본 표본');assert page.locator('.current-outside').count()==0;assert all(abs(a-8.4)<1e-8 and abs(z-8.58)<1e-8 for a,z in ranges())
  page.set_viewport_size({'width':1600,'height':1000});page.screenshot(path=str(OUT/'v6-readout.png'))
  page.get_by_role('button',name='앞발 접촉력 합 최솟값 시점으로 이동',exact=True).click();expect(page.get_by_label('step 직접 입력',exact=True)).to_have_value('420')
  page.get_by_role('button',name='앞발 접촉력 합 최댓값 시점으로 이동',exact=True).click();expect(page.get_by_label('step 직접 입력',exact=True)).to_have_value('429')
  page.get_by_text('관심 구간 저장 · 내보내기',exact=True).click();download=page.get_by_text('공통 구간 내보내기',exact=True);download.click();href=page.get_by_role('link',name='CSV',exact=True).get_attribute('href')
  exported=page.request.get('http://127.0.0.1:8765'+href);assert exported.ok
  rows=list(csv.DictReader(io.StringIO(exported.text().lstrip('\ufeff'))));assert len(rows)==10 and rows[0]['_step']=='420' and rows[-1]['_step']=='429'
  page.keyboard.press('Escape');page.get_by_text('관심 구간 저장 · 내보내기',exact=True).click()
  page.get_by_role('button',name='기록 재생',exact=True).click();page.wait_for_timeout(350);expect(page.get_by_label('step 직접 입력',exact=True)).to_have_value('429');expect(page.get_by_role('button',name='기록 재생',exact=True)).to_be_visible()
  check('exact current/reference/delta, ten-sample window, original extrema jumps, same-window CSV export and playback stops at range end')
  page.get_by_role('button',name='수치 비교',exact=True).click();page.get_by_role('button',name='몸의 움직임',exact=True).click();page.get_by_role('button',name='현재 ±1초',exact=True).click()
  canvas=page.locator('.run-analysis .chart-canvas').first;canvas.scroll_into_view_if_needed();box=canvas.bounding_box();before=ranges()[0]
  page.mouse.move(box['x']+box['width']*.6,box['y']+box['height']*.5);page.keyboard.down('Alt');page.mouse.wheel(0,-500);page.keyboard.up('Alt');page.wait_for_timeout(350)
  after=ranges();assert after[0][1]-after[0][0]<before[1]-before[0] and all(r==after[0] for r in after)
  canvas.dblclick(position={'x':box['width']*.5,'y':box['height']*.5});page.wait_for_timeout(150);assert all(abs(a)<1e-8 and abs(z-25)<1e-8 for a,z in ranges())
  window(8.3,8.9);page.get_by_label('분석 그래프 평활 계수').fill('0.6');canvas.scroll_into_view_if_needed();box=canvas.bounding_box();page.mouse.move(box['x']+box['width']*.55,box['y']+box['height']*.5);page.wait_for_timeout(250)
  tip=canvas.inner_text();assert '원본' in tip and '평활' in tip and 'step' in tip;page.get_by_label('분석 그래프 평활 계수').fill('0')
  page.get_by_label('그래프 배치').select_option('1');assert page.locator('.run-analysis .chart-canvas').first.bounding_box()['height']==360
  page.get_by_label('그래프 배치').select_option('2');page.wait_for_timeout(120);
  img=Image.open(io.BytesIO(canvas.locator('canvas').screenshot())).convert('RGB');orange=sum(1 for r,g,b in img.get_flattened_data() if r>150 and 70<g<145 and b<90 and r>g*1.3);assert orange>100,('cursor lost after resize',orange);report['cursor_pixels_after_resize']=orange
  assert float(canvas.get_attribute('data-y-min'))>-.8 and float(canvas.get_attribute('data-y-max'))<.8
  page.evaluate('scrollTo(0,0)');page.screenshot(path=str(OUT/'v6-focused-signals.png'))
  check('real Alt+wheel zoom shared by every graph, global reset, raw/EMA tooltip, one/two-column graph sizes')
  page.get_by_role('button',name='신호 선택',exact=True).click();d=page.get_by_role('dialog',name='확인할 신호 선택');d.get_by_label('신호 검색',exact=True).fill('앞발 접촉력 합');d.get_by_role('checkbox').check();d.get_by_role('button',name='선택 완료',exact=True).click();expect(page.locator('.custom-signals-tag')).to_contain_text('5개')
  page.locator('.analysis-catalog>summary').click();page.get_by_label('전체 신호 검색').fill('토크');expect(page.get_by_role('heading',name='이 기록에서 찾을 수 없는 신호입니다')).to_be_visible();page.get_by_label('전체 신호 검색').fill('');page.get_by_role('checkbox',name='미수집 분류도 보기').check();expect(page.locator('.signal-family')).to_have_count(11);page.locator('.analysis-catalog>summary').click()
  check('custom fields, uncollected torque explained without zero graphs, full 11-family catalog loaded only on demand')
  page.get_by_role('button',name='3D · 영상',exact=True).click();page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.wait_for_timeout(1200)
  expect(page.get_by_label('공통 구간 시작')).to_have_value('7.7');expect(page.get_by_label('공통 구간 종료')).to_have_value('12.02')
  pair=[page.locator('.replay-grid .robot-card').bounding_box(),page.locator('.replay-grid .media-card').bounding_box()];assert abs(pair[0]['width']-pair[1]['width'])<2
  page.get_by_label('확인할 부위',exact=True).select_option('FR_calf_joint');page.wait_for_function("document.querySelector('.robot-viewer')?.dataset.highlightJoint==='FR_calf_joint'")
  expect(page.get_by_role('button',name='명령 추종',exact=True)).to_have_attribute('aria-pressed','true');expect(page.locator('.run-analysis .scalar-card')).to_have_count(3)
  page.locator('.robot-viewer canvas').evaluate('(c)=>c.dataset.persistV6="yes"');page.get_by_role('button',name='확대해서 분석',exact=True).click();d=page.get_by_role('dialog',name='3D 확대 분석');assert d.locator('canvas[data-persist-v6="yes"]').count()==1
  expect(d.locator('.joint-values')).to_contain_text('미수집');assert all(abs(float(x)-7.7)<1e-8 for x in d.locator('.chart-canvas').evaluate_all('(xs)=>xs.map(x=>x.dataset.rangeStart)'))
  d.get_by_label('확인할 부위',exact=True).select_option('__body__');expect(d.locator('.inspector-heading h3')).to_have_text('몸통');page.wait_for_function("document.querySelector('.robot-viewer')?.dataset.highlightJoint==='__body__'")
  initial=int(d.get_by_label('step 직접 입력').input_value());d.get_by_role('button',name='기록 재생',exact=True).click();page.wait_for_timeout(450);d.get_by_role('button',name='재생 정지',exact=True).click();assert int(d.get_by_label('step 직접 입력').input_value())>initial
  page.screenshot(path=str(OUT/'v6-expanded.png'));page.set_viewport_size({'width':1280,'height':720});page.wait_for_timeout(150);panel=d.locator('.joint-inspector').bounding_box();plot=d.locator('.inspector-plots .chart-canvas').first.bounding_box();report['small_inspector']={'panel':panel,'plot':plot};assert plot['y']+plot['height']<=panel['y']+panel['height']+1;page.screenshot(path=str(OUT/'v6-expanded-1280.png'));page.set_viewport_size({'width':1600,'height':1000});page.keyboard.press('Escape');assert page.locator('canvas[data-persist-v6="yes"]').count()==1
  assert len(report['robot_rrd_requests'])==1
  page.get_by_label('영상 출처',exact=True).select_option('Isaac Sim');expect(page.get_by_text('이 실행에 연결된 Isaac Sim 영상이 없습니다.',exact=True)).to_be_visible();page.get_by_label('영상 출처',exact=True).select_option('MuJoCo')
  page.get_by_role('combobox',name='MuJoCo 영상 선택',exact=True).select_option(index=1);page.wait_for_timeout(150)
  page.evaluate('scrollTo(0,0)');page.screenshot(path=str(OUT/'v6-replay.png'))
  check('clip range drives all graphs; equal-width scene/video; part changes analysis group; persistent expanded viewer shares range and playback; uncollected Isaac source')
  page.get_by_role('button',name='다른 실행과 비교',exact=True).click();d=page.get_by_role('dialog',name='영상·신호 비교');d.get_by_label('비교할 실행',exact=True).select_option('bdf1e323d2e267b9ec5a');d.locator('.chart-canvas').wait_for();expect(d.locator('video')).to_have_count(2);d.get_by_role('button',name='나란히 보기',exact=True).click();expect(d.locator('.chart-canvas')).to_have_count(2);page.keyboard.press('Escape')
  tab('센서');page.locator('.sensor-quality .quality-metrics').wait_for();page.locator('.sensor-viewport canvas').wait_for(timeout=60000);page.wait_for_timeout(600);expect(page.locator('.sensor-quality')).to_contain_text('93.04');expect(page.locator('.sensor-quality')).to_contain_text('254');expect(page.locator('.sensor-quality')).to_contain_text('19');expect(page.locator('.temporal-quality')).to_contain_text('미기록')
  page.screenshot(path=str(OUT/'v6-sensors.png'));page.locator('.sensor-viewport canvas').evaluate('(c)=>c.dataset.sensorV6="yes"');page.get_by_role('button',name='크게 보기',exact=True).click();d=page.get_by_role('dialog',name='센서 원본 크게 보기');assert d.locator('canvas[data-sensor-v6="yes"]').count()==1;page.keyboard.press('Escape')
  check('two-video comparison retained; actual sensor validity 254/273, 19 missing cells, coverage map, unknown timing stays unknown; same canvas expansion')
  area('학습·평가');page.locator('.scalar-card .chart-canvas canvas').first.wait_for();page.get_by_role('button',name='학습 설정',exact=False).click();d=page.get_by_role('dialog',name='학습 설정');assert d.locator('code,pre').count()==0;page.keyboard.press('Escape');page.screenshot(path=str(OUT/'v6-training.png'));tab('평가');expect(page.get_by_role('heading',name='조건별 평가',exact=True)).to_be_visible()
  check('learning grouped plots and readable settings retained; evaluation still separate from execution samples')
  for width in [1600,1280,1024,768,390]:
   page.set_viewport_size({'width':width,'height':900});area('실행 기록');tab('신호');page.wait_for_timeout(180);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),('signals overflow',width)
   if width==390:page.screenshot(path=str(OUT/'v6-mobile.png'))
   tab('센서');page.wait_for_timeout(150);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),('sensors overflow',width)
   report['responsive'].append({'width':width,'signals_overflow':False,'sensors_overflow':False})
  page.set_viewport_size({'width':1600,'height':1000});page.get_by_label('현재 정책',exact=True).select_option('14bab646b44ff3c58c29');area('실행 기록');tab('신호');page.get_by_role('combobox',name='실행 기록',exact=True).select_option('2b51ed7e1d07869249fd');page.locator('.run-analysis .scalar-card').first.wait_for();assert page.locator('.run-analysis .question-tabs button').count()>=2
  page.get_by_label('현재 정책',exact=True).select_option('beae4de0438916e5ff46');expect(page.get_by_role('heading',name='실행 기록이 없습니다',exact=True)).to_be_visible();area('정책 구조');tab('입출력');expect(page.get_by_role('heading',name='저장된 관측 명세가 없습니다',exact=True)).to_be_visible()
  check('desktop/tablet/mobile without page overflow; real-robot stored telemetry works; generic policy missing-record states remain truthful')
  assert not report['errors'],report['errors'];assert not report['api_errors'],report['api_errors'];assert not report['external_requests'],report['external_requests'];report['status']='passed'
 except Exception as e:
  report['status']='failed';report['failure']=str(e);page.screenshot(path=str(OUT/'v6-failure.png'));raise
 finally:
  (OUT/'v6-browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));b.close()
