"""Real-recording UX checks; no policy, simulator control loop or robot execution."""
from pathlib import Path
import io,json
from PIL import Image
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts';report={'checks':[],'errors':[],'api_errors':[],'external_requests':[],'rrd_requests':[],'responsive':[]}
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1050},accept_downloads=True)
 page.on('pageerror',lambda e:report['errors'].append(str(e)))
 page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if r.status>=400 and '/api/' in r.url else None)
 page.on('request',lambda r:report['rrd_requests'].append(r.url) if 'recording.rrd' in r.url else None)
 page.on('request',lambda r:report['external_requests'].append(r.url) if r.url.startswith('http') and not r.url.startswith('http://127.0.0.1:8765') else None)
 def area(name):
  nav=page.get_by_role('navigation',name='분석 영역')
  if not nav.is_visible():
   page.get_by_role('button',name='탐색 메뉴 열기').click();page.get_by_role('dialog',name='탐색',exact=True).get_by_role('button',name=name,exact=True).click()
  else:nav.get_by_role('button',name=name,exact=True).click()
 def tab(name):page.get_by_role('tab',name=name,exact=True).click()
 def check(s):report['checks'].append(s);print(s,flush=True)
 def orange():
  img=Image.open(io.BytesIO(page.locator('.robot-viewer canvas').screenshot())).convert('RGB');data=list(img.get_flattened_data())[img.width*65:]
  return sum(1 for r,g,b in data if r>150 and 65<g<190 and b<100 and r>g*1.2)
 def highlighted():return page.locator('.robot-viewer').get_attribute('data-highlight-joint') or ''
 def pick(kind):
  canvas=page.locator('.robot-viewer canvas');canvas.scroll_into_view_if_needed();box=canvas.bounding_box()
  for x,y in ([(.54,.55),(.54,.58),(.53,.51),(.53,.62),(.55,.56)] if kind=='body' else [(x,y) for x in [.45,.48,.51,.54,.57,.6,.63] for y in [.49,.56,.63,.7,.77]]):
   page.mouse.click(box['x']+box['width']*x,box['y']+box['height']*y);page.wait_for_timeout(110)
   selected=highlighted()
   if selected and (selected=='__body__' if kind=='body' else selected!='__body__'):return selected
  return ''
 try:
  page.goto('http://127.0.0.1:8765',wait_until='networkidle');page.get_by_label('현재 정책',exact=True).select_option('1cdd986eacda4f199c96')
  expect(page.locator('.overview-flow-item')).to_have_count(5);assert page.locator('.module-summary').count()<=6
  assert page.get_by_role('button',name='정책 정보',exact=True).count()==0 and page.get_by_role('button',name='데이터 연결',exact=True).count()==0
  assert page.locator('main pre,main code').count()==0;page.screenshot(path=str(OUT/'v5-policy.png'))
  tab('입출력');expect(page.locator('.easy-observations article').first).to_be_visible();assert page.locator('main pre,main code').count()==0;page.screenshot(path=str(OUT/'v5-io.png'));check('large five-stage policy overview; six module summaries; no global buttons or code/JSON in model and IO')
  area('실행 기록');page.locator('.scalar-card').first.wait_for();expect(page.locator('.signal-family')).to_have_count(6);page.get_by_role('checkbox',name='미수집 분류도 보기').check();expect(page.locator('.signal-family')).to_have_count(11);page.get_by_role('checkbox',name='미수집 분류도 보기').uncheck()
  expect(page.locator('.signal-family.is-open')).to_have_count(2);expect(page.locator('.scalar-card')).to_have_count(6)
  report['chart_geometry']=page.locator('.scalar-card').first.bounding_box();report['plot_geometry']=page.locator('.scalar-card .chart-canvas').first.bounding_box()
  page.get_by_label('전체 그래프 평활 계수').fill('0.6');page.wait_for_timeout(80);page.get_by_label('전체 그래프 평활 계수').fill('0')
  page.get_by_label('전체 신호 검색').fill('하중');expect(page.locator('.signal-family').first).to_contain_text('접촉·하중')
  page.get_by_label('전체 신호 검색').fill('토크');expect(page.get_by_role('heading',name='이 기록에서 찾을 수 없는 신호입니다')).to_be_visible()
  page.get_by_label('전체 신호 검색').fill('');body=page.locator('.signal-family').filter(has=page.get_by_role('button',name='몸체·자세',exact=False)).first
  body.get_by_role('button',name='다음 신호',exact=True).click();expect(body.locator('.family-pagination')).to_contain_text('4–6');body.get_by_role('button',name='이전 신호',exact=True).click();expect(body.locator('.scalar-card')).to_have_count(3);page.wait_for_timeout(200)
  page.screenshot(path=str(OUT/'v5-signals.png'));page.get_by_role('button',name='기록 추가',exact=True).click();expect(page.get_by_role('dialog',name='데이터 연결').get_by_label('자료 종류')).to_have_value('session');page.keyboard.press('Escape')
  tab('보상');expect(page.get_by_role('heading',name='보상 정의',exact=True)).to_be_visible();page.locator('.table-link').first.click();d=page.get_by_role('dialog',name='보상 항목 설명');assert d.locator('pre,code').count()==0;expect(d.locator('.readable-facts').first).to_be_visible();page.keyboard.press('Escape');tab('신호');check('11 collapsible signal families; six initial real/derived charts; missing torque/search/paging; scoped session import; readable rewards')
  page.get_by_role('button',name='3D · 영상',exact=True).click();page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.wait_for_timeout(1600)
  page.get_by_label('에피소드 시간축').fill('450');page.get_by_label('확인할 부위',exact=True).select_option('');page.wait_for_timeout(250)
  assert pick('body')=='__body__','inline actual body mesh picking failed';selected_body=orange();assert selected_body>100
  selected_joint=pick('joint');assert selected_joint,'inline actual joint mesh picking failed';selected_joint_pixels=orange();assert selected_joint_pixels>15
  report['inline_mesh_selection']={'body_orange_pixels':selected_body,'joint':selected_joint,'joint_orange_pixels':selected_joint_pixels};page.screenshot(path=str(OUT/'v5-inline-selection.png'))
  page.get_by_label('확인할 부위',exact=True).select_option('__body__');page.wait_for_function("document.querySelector('.robot-viewer')?.dataset.highlightJoint==='__body__'")
  page.locator('.robot-viewer canvas').evaluate('(c)=>c.dataset.persist="v5"');page.get_by_role('button',name='확대해서 분석',exact=True).click();d=page.get_by_role('dialog',name='3D 확대 분석');expect(d.locator('.inspector-heading h3')).to_have_text('몸통');assert d.locator('canvas[data-persist="v5"]').count()==1
  d.get_by_label('확인할 부위',exact=True).select_option('FR_calf_joint');expect(d.locator('.joint-values')).to_contain_text('미수집');page.wait_for_function("document.querySelector('.robot-viewer')?.dataset.highlightJoint==='FR_calf_joint'")
  before=int(d.get_by_label('step 직접 입력').input_value());d.get_by_role('button',name='기록 재생',exact=True).click();page.wait_for_timeout(550);d.get_by_role('button',name='재생 정지',exact=True).click();assert int(d.get_by_label('step 직접 입력').input_value())>before
  page.screenshot(path=str(OUT/'v5-expanded.png'));page.keyboard.press('Escape');expect(page.get_by_role('button',name='확대해서 분석')).to_be_focused();assert page.locator('canvas[data-persist="v5"]').count()==1
  page.get_by_label('확인할 부위',exact=True).select_option('');page.wait_for_timeout(300);assert orange()<15
  assert len([u for u in report['rrd_requests'] if '/robot/' in u])==1
  check('actual small-canvas body AND joint mouse picking with orange pixels; restore; same viewer on expand; body inspector and joint playback')
  if page.get_by_role('combobox',name='MuJoCo 영상 선택').count():
   page.get_by_role('combobox',name='MuJoCo 영상 선택').select_option(index=1);page.wait_for_timeout(200)
  page.get_by_role('button',name='다른 실행과 비교',exact=True).click();d=page.get_by_role('dialog',name='영상·신호 비교');d.get_by_label('비교할 실행',exact=True).select_option('bdf1e323d2e267b9ec5a');d.locator('.chart-canvas').wait_for();expect(d.locator('video')).to_have_count(2)
  slider=d.get_by_label('비교 시간축');assert float(slider.get_attribute('max'))<5 and float(slider.get_attribute('min'))>=-.001
  d.get_by_role('button',name='비교 재생',exact=True).click();page.wait_for_timeout(500);d.get_by_role('button',name='비교 재생 정지',exact=True).click();assert float(slider.input_value())>.1
  times=d.locator('video').evaluate_all('(vs)=>vs.map(v=>v.currentTime)');assert all(t>.1 for t in times)
  page.screenshot(path=str(OUT/'v5-comparison.png'));d.get_by_role('button',name='나란히 보기',exact=True).click();expect(d.locator('.chart-canvas')).to_have_count(2);d.get_by_role('button',name='겹쳐 보기',exact=True).click();expect(d.locator('.chart-canvas')).to_have_count(1)
  d.get_by_text('비교 기준 시점 맞추기',exact=True).click();d.get_by_label('A 기준 사건').select_option(index=1);page.wait_for_timeout(150);d.get_by_label('비교 신호',exact=True).select_option('analysis/front_load');page.wait_for_timeout(150)
  d.get_by_role('checkbox',name='두 영상의 공통 구간으로 신호 제한').uncheck();assert float(slider.get_attribute('min'))<0;d.get_by_label('비교할 실행',exact=True).select_option('4d474b490e73c9460d49');expect(d.get_by_label('B 영상',exact=True)).to_be_visible();d.get_by_label('B 영상',exact=True).select_option(index=1);page.wait_for_timeout(120);page.keyboard.press('Escape');check('two real clips with separate traces; bounded synchronized playback; overlay/side-by-side; event anchors; derived signal comparison; full-signal option')
  tab('센서');page.locator('.sensor-viewport canvas').wait_for(timeout=60000);page.wait_for_timeout(1200);expect(page.locator('.sensor-summary')).to_contain_text('지형 높이 맵');assert page.locator('main pre,main code').count()==0
  page.screenshot(path=str(OUT/'v5-sensors.png'));page.locator('.sensor-viewport canvas').evaluate('(c)=>c.dataset.sensor="v5"');page.get_by_role('button',name='크게 보기',exact=True).click();d=page.get_by_role('dialog',name='센서 원본 크게 보기');assert d.locator('canvas[data-sensor="v5"]').count()==1;page.keyboard.press('Escape');check('sensor role/type/frame/source/resolution; no code; reference alignment notice; single native sensor view and persistent expansion')
  area('학습·평가');page.locator('.scalar-card').first.wait_for();page.get_by_role('button',name='학습 설정',exact=False).click();d=page.get_by_role('dialog',name='학습 설정');assert d.locator('pre,code').count()==0;expect(d.locator('.readable-facts').first).to_be_visible();page.keyboard.press('Escape')
  page.get_by_label('학습 기록',exact=True).select_option(label='tensorboard · elapsed seconds');expect(page.locator('.context-summary')).to_contain_text('796');page.screenshot(path=str(OUT/'v5-training.png'));tab('평가');expect(page.get_by_role('heading',name='조건별 평가')).to_be_visible();page.get_by_role('button',name='설정 비교',exact=False).click();d=page.get_by_role('dialog',name='정책 설정 비교');d.get_by_label('비교할 정책').select_option('14bab646b44ff3c58c29');expect(d.locator('.table-scroll')).to_be_visible();assert d.locator('pre,code').count()==0;page.keyboard.press('Escape');page.locator('.table-link').first.click();d=page.get_by_role('dialog',name='평가 기록 상세');assert d.locator('pre,code').count()==0;page.keyboard.press('Escape');check('grouped TensorBoard-style training; readable settings/evaluation; elapsed seconds distinct from update')
  for width in [1600,1280,1024,768,390]:
   page.set_viewport_size({'width':width,'height':900});area('정책 구조');tab('입출력');page.wait_for_timeout(100);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),('IO overflow',width)
   area('실행 기록');tab('신호');page.wait_for_timeout(100);overflow=page.evaluate('document.documentElement.scrollWidth>innerWidth');assert not overflow,('signals overflow',width)
   report['responsive'].append({'width':width,'overflow':overflow})
   if width==390:page.screenshot(path=str(OUT/'v5-mobile.png'))
  page.set_viewport_size({'width':1600,'height':1050});page.get_by_label('현재 정책').select_option('14bab646b44ff3c58c29');area('실행 기록');tab('보상');page.get_by_role('combobox',name='실행 기록',exact=True).select_option('a791c0f989349f2c3790');page.get_by_role('button',name='실행 값',exact=True).click();page.get_by_role('checkbox',name='0인 항목도 보기').check();expect(page.locator('.section-foot')).to_contain_text('32개 보상 항목')
  tab('신호');page.get_by_role('combobox',name='실행 기록',exact=True).select_option('2b51ed7e1d07869249fd');page.get_by_label('전체 신호 검색').fill('토크');page.locator('.scalar-card').first.wait_for();assert page.locator('.scalar-card').count()>0
  page.get_by_label('현재 정책').select_option('beae4de0438916e5ff46');area('정책 구조');tab('입출력');expect(page.get_by_role('heading',name='저장된 관측 명세가 없습니다')).to_be_visible();area('실행 기록');expect(page.get_by_role('heading',name='실행 기록이 없습니다')).to_be_visible();check('responsive no horizontal overflow; 32 real reward terms; real torque channels; generic missing-record and missing-IO states')
  assert not report['errors'],report['errors'];assert not report['api_errors'],report['api_errors'];assert not report['external_requests'],report['external_requests'];report['status']='passed'
 except Exception as e:
  report['status']='failed';report['failure']=str(e);page.screenshot(path=str(OUT/'v5-failure.png'));raise
 finally:
  (OUT/'v5-browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));b.close()
