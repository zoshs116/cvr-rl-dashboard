"""Actual local-recording UX regression checks; never executes a policy or robot."""
from pathlib import Path
import io
import json
from PIL import Image
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts'
report={'checks':[],'errors':[],'external_requests':[],'rrd_requests':[],'responsive':[]}

with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl'])
 page=browser.new_page(viewport={'width':1600,'height':1050},accept_downloads=True)
 page.on('pageerror',lambda e:report['errors'].append(str(e)))
 page.on('request',lambda r:report['external_requests'].append(r.url) if r.url.startswith('http') and not r.url.startswith('http://127.0.0.1:8765') else None)
 page.on('request',lambda r:report['rrd_requests'].append(r.url) if 'recording.rrd' in r.url else None)
 def area(name):
  nav=page.get_by_role('navigation',name='분석 영역')
  if not nav.is_visible():
   page.get_by_role('button',name='탐색 메뉴 열기').click()
   page.get_by_role('dialog',name='탐색',exact=True).get_by_role('button',name=name,exact=True).click()
  else:nav.get_by_role('button',name=name,exact=True).click()
 def tab(name):page.get_by_role('tab',name=name,exact=True).click()
 def check(message):report['checks'].append(message);print(message,flush=True)
 def orange_pixels():
  canvas=page.locator('.robot-viewer canvas')
  img=Image.open(io.BytesIO(canvas.screenshot())).convert('RGB')
  return sum(1 for r,g,b in list(img.get_flattened_data())[img.width*90:] if r>150 and 65<g<190 and b<100 and r>g*1.2)
 try:
  page.goto('http://127.0.0.1:8765',wait_until='networkidle')
  page.get_by_label('현재 정책',exact=True).select_option('1cdd986eacda4f199c96')
  expect(page.get_by_role('heading',name='Go2 7895 · 통합 분석',exact=True)).to_be_visible()
  page.get_by_role('button',name='탐색 접기',exact=True).click()
  assert page.locator('.app-shell').evaluate('(e)=>e.classList.contains("sidebar-collapsed")')
  page.reload(wait_until='networkidle')
  assert page.get_by_role('button',name='탐색 펼치기',exact=True).is_visible()
  page.get_by_role('button',name='탐색 펼치기',exact=True).click()
  area('실행 기록');page.locator('.scalar-card').first.wait_for()
  assert 1<=page.locator('.scalar-card').count()<=3
  page.screenshot(path=str(OUT/'v4-signals.png'))
  page.get_by_role('button',name='신호 선택',exact=False).click()
  picker=page.get_by_role('dialog',name='확인할 신호 선택')
  picker.get_by_label('신호 검색').fill('높이');expect(picker.locator('.signal-choice')).to_have_count(1)
  picker.get_by_label('신호 검색').fill('토크');expect(picker.locator('.picker-empty')).to_contain_text('미수집')
  page.keyboard.press('Escape');check('collapsed navigation persistence; capability presets; Korean height aliases and explicit missing torque')
  page.get_by_label('확인 목적').select_option('tracking')
  page.locator('.scalar-card').first.wait_for();expect(page.locator('.scalar-legend').first.get_by_role('button')).to_have_count(2)
  expect(page.locator('.scalar-card')).to_have_count(2)
  page.get_by_label('그래프 평활 계수',exact=True).fill('0.5');expect(page.locator('.board-note')).to_contain_text('원본')
  page.get_by_label('가로축',exact=True).select_option('step')
  legend=page.locator('.scalar-legend').first.get_by_role('button').first
  legend.click();expect(legend).to_have_attribute('aria-pressed','false');legend.click()
  card=page.locator('.scalar-card').first
  card.get_by_role('button',name='고정',exact=False).click()
  expect(card).to_have_class('scalar-card pinned')
  card.get_by_role('button',name='그래프 확대',exact=False).click()
  plot=page.get_by_role('dialog');expect(plot.locator('.chart-canvas')).to_be_visible()
  page.keyboard.press('Escape');page.get_by_label('그래프 평활 계수',exact=True).fill('0')
  check('TensorBoard-style cards; matching-unit position/target overlay; separate error/velocity; smoothing/legend/pin/expand/axis')
  page.get_by_label('step 직접 입력').fill('450');page.get_by_label('step 직접 입력').press('Tab')
  page.get_by_role('checkbox',name='선택 전후 100 step만').check()
  page.locator('.download-menu>summary').click()
  with page.expect_download() as dl:page.locator('.dropdown-content a').filter(has_text='JSON').click()
  dl.value.save_as(OUT/'v4-window.json');doc=json.loads((OUT/'v4-window.json').read_text())
  assert doc['selection']['start_step']==350 and doc['selection']['end_step']==550
  assert doc['rows']==201 and doc['raw_unsmoothed'] and doc['signal_specs']
  page.get_by_role('checkbox',name='선택 전후 100 step만').uncheck()
  page.get_by_role('button',name='관심 시점·구간 저장',exact=True).click()
  d=page.get_by_role('dialog',name='관심 시점·구간 저장');d.get_by_placeholder('확인하고 싶은 변화').fill('V4 검증용 구간');d.get_by_role('button',name='저장하기').click()
  page.get_by_role('button',name='V4 검증용 구간 삭제').click()
  page.get_by_role('button',name='다른 실행과 비교',exact=True).click()
  d=page.get_by_role('dialog',name='실행 기록 비교');d.get_by_label('비교할 실행',exact=True).select_option('bdf1e323d2e267b9ec5a')
  expect(d.locator('.chart-canvas')).to_have_count(2);page.keyboard.press('Escape')
  check('exact 201-row raw interval download with specs; mark save/delete; real 8cm/9cm comparison')
  page.get_by_role('button',name='3D · 영상',exact=True).click()
  page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.wait_for_timeout(1800)
  layout=page.evaluate('''()=>{const a=document.querySelector('.inline-viewer-host').getBoundingClientRect(),b=document.querySelector('.video-frame').getBoundingClientRect();return {left:a.width,right:b.width,left_h:a.height,right_h:b.height}}''')
  assert abs(layout['left']-layout['right'])<1 and abs(layout['left_h']-layout['right_h'])<1
  report['equal_panes']=layout
  page.get_by_label('영상 출처',exact=True).select_option('Isaac Sim');expect(page.locator('.media-empty')).to_contain_text('Isaac Sim')
  assert page.locator('.video-frame').count()==1
  page.get_by_label('영상 출처',exact=True).select_option('MuJoCo');expect(page.locator('video')).to_be_visible()
  page.get_by_label('에피소드 시간축').fill('450');page.wait_for_timeout(200)
  page.locator('video').evaluate('v=>{v.currentTime=1;return v.play()}');page.wait_for_timeout(600)
  assert int(page.get_by_label('step 직접 입력').input_value())>450
  page.get_by_label('에피소드 시간축').fill('450');page.wait_for_timeout(100)
  assert page.locator('video').evaluate('v=>v.paused')
  check('native video drives the common cursor; manual seek pauses video and keeps the chosen sample')
  page.get_by_label('확인할 관절',exact=True).select_option('')
  page.wait_for_function("document.querySelector('.robot-viewer')?.dataset.highlightJoint === ''")
  page.locator('.robot-viewer canvas').evaluate('(c)=>c.dataset.persist="v4-verified"')
  page.screenshot(path=str(OUT/'v4-replay.png'))
  page.get_by_role('button',name='확대해서 분석',exact=True).click()
  d=page.get_by_role('dialog',name='3D 확대 분석');expect(d).to_be_visible()
  assert d.locator('canvas[data-persist="v4-verified"]').count()==1
  d.get_by_label('확인할 관절',exact=True).select_option('FL_thigh_joint')
  page.wait_for_function("document.querySelector('.robot-viewer')?.dataset.highlightJoint === 'FL_thigh_joint'")
  page.wait_for_timeout(350);selected_pixels=orange_pixels()
  d.get_by_label('확인할 관절',exact=True).select_option('')
  page.wait_for_function("document.querySelector('.robot-viewer')?.dataset.highlightJoint === ''")
  page.wait_for_timeout(350);restored_pixels=orange_pixels()
  assert selected_pixels>restored_pixels+50
  # Pick real 3D geometry through Chromium mouse events, not synthetic selection events.
  box=d.locator('.robot-viewer canvas').bounding_box();picked=False
  for nx,ny in [(.54,.56),(.5,.57),(.57,.62),(.47,.65),(.53,.68),(.55,.5),(.6,.55),(.49,.47),(.52,.61),(.6,.65)]:
   page.mouse.click(box['x']+nx*box['width'],box['y']+ny*box['height']);page.wait_for_timeout(180)
   if d.locator('.joint-inspector').count():picked=True;break
  assert picked,'actual 3D joint mesh picking failed'
  report['actual_mesh_pick']=d.locator('.inspector-heading h3').inner_text()
  expect(d.locator('.joint-values')).to_contain_text('미수집')
  for joint in ['FR_calf_joint','FL_hip_joint','RR_thigh_joint','FR_calf_joint']:
   d.get_by_label('확인할 관절',exact=True).select_option(joint)
  page.wait_for_function("document.querySelector('.robot-viewer')?.dataset.highlightJoint === 'FR_calf_joint'")
  expect(d.locator('.inspector-heading h3')).to_contain_text('오른쪽 앞다리')
  d.get_by_role('button',name='속도·토크',exact=True).click();expect(d.locator('.scalar-card')).to_have_count(1)
  d.get_by_role('button',name='위치·추종 오차',exact=True).click();expect(d.locator('.scalar-card')).to_have_count(2)
  # Orbit and zoom in the existing scene, then exercise the shared playback clock.
  box=d.locator('.robot-viewer canvas').bounding_box()
  page.mouse.move(box['x']+box['width']*.5,box['y']+box['height']*.5);page.mouse.down();page.mouse.move(box['x']+box['width']*.57,box['y']+box['height']*.53,steps=8);page.mouse.up();page.mouse.wheel(0,-150)
  before=int(d.get_by_label('step 직접 입력').input_value());d.get_by_role('button',name='기록 재생',exact=True).click();page.wait_for_timeout(750);d.get_by_role('button',name='재생 정지',exact=True).click()
  after=int(d.get_by_label('step 직접 입력').input_value());assert after>before
  report['playback']={'before':before,'after_750ms':after}
  page.screenshot(path=str(OUT/'v4-expanded.png'))
  page.keyboard.press('Escape');expect(page.get_by_role('button',name='확대해서 분석',exact=True)).to_be_focused()
  assert page.locator('canvas[data-persist="v4-verified"]').count()==1
  for _ in range(2):
   page.get_by_role('button',name='확대해서 분석',exact=True).click();page.keyboard.press('Escape')
  assert len(report['rrd_requests'])==1,report['rrd_requests']
  report['highlight_pixels']={'selected':selected_pixels,'restored':restored_pixels}
  check('equal 3D/video panes; source toggle; actual mesh click; orange highlight/restore; rapid selection; same canvas across 3 expansions; orbit/zoom; playback; Escape/focus')
  for width in [1600,1280,1024,768,390]:
   page.set_viewport_size({'width':width,'height':1000});page.wait_for_timeout(120)
   overflow=page.evaluate('document.documentElement.scrollWidth>innerWidth');assert not overflow,('replay overflow',width)
   report['responsive'].append({'width':width,'replay_overflow':overflow})
   if width in [768,390]:
    page.get_by_role('button',name='확대해서 분석',exact=True).click();d=page.get_by_role('dialog',name='3D 확대 분석');page.wait_for_timeout(120)
    assert not d.evaluate('(e)=>e.scrollWidth>e.clientWidth+1'),('dialog overflow',width)
    assert d.locator('.joint-inspector').is_visible()
    page.screenshot(path=str(OUT/f'v4-expanded-{width}.png'));page.keyboard.press('Escape')
   if width==390:page.screenshot(path=str(OUT/'v4-mobile.png'))
  page.set_viewport_size({'width':1600,'height':1050})
  area('학습·평가');expect(page.locator('.scalar-card').first).to_be_visible()
  page.get_by_label('학습 기록',exact=True).select_option(label='tensorboard · elapsed seconds');expect(page.locator('.context-summary')).to_contain_text('796')
  expect(page.locator('.scalar-card footer').first).to_contain_text('경과')
  expect(page.locator('main')).to_contain_text('평균 에피소드 길이')
  page.screenshot(path=str(OUT/'v4-training.png'));tab('평가');expect(page.get_by_role('heading',name='조건별 평가')).to_be_visible()
  page.get_by_label('현재 정책',exact=True).select_option('14bab646b44ff3c58c29');area('실행 기록');tab('보상')
  page.get_by_role('combobox',name='실행 기록',exact=True).select_option('a791c0f989349f2c3790')
  page.get_by_role('checkbox',name='0인 항목도 보기').check();expect(page.locator('.section-foot')).to_contain_text('32개 보상 항목')
  tab('신호');page.get_by_role('combobox',name='실행 기록',exact=True).select_option('2b51ed7e1d07869249fd');page.get_by_label('확인 목적').select_option('tracking')
  expect(page.locator('.scalar-card').first).to_be_visible()
  page.screenshot(path=str(OUT/'v4-legacy-telemetry.png'))
  page.get_by_label('현재 정책',exact=True).select_option('beae4de0438916e5ff46');area('정책 구조');tab('입출력')
  expect(page.locator('main')).to_contain_text('Cartpole');area('실행 기록');expect(page.get_by_role('heading',name='실행 기록이 없습니다')).to_be_visible()
  check('responsive 1600/1280/1024/768/390 without overflow; training 796 time samples; 32 actual reward terms; legacy articulation tracking; generic CartPole missing-state handling')
  assert not report['errors'],report['errors'];assert not report['external_requests'],report['external_requests']
  report['status']='passed'
 except Exception as e:
  report['status']='failed';report['failure']=str(e);page.screenshot(path=str(OUT/'v4-failure.png'));raise
 finally:
  (OUT/'v4-browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));browser.close()
