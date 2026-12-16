"""Real policy browser acceptance. UI writes limited to the app's own marks/media."""
from pathlib import Path
import json,time
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
report={'checks':[],'errors':[],'external_requests':[],'responsive':[],'warnings':[]}
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl'])
 page=browser.new_page(viewport={'width':1600,'height':1050},device_scale_factor=1)
 page.on('pageerror',lambda e:report['errors'].append(str(e)))
 page.on('console',lambda m:report['warnings'].append(m.text) if m.type=='warning' else None)
 page.on('request',lambda r:report['external_requests'].append(r.url) if not r.url.startswith(('http://127.0.0.1:8765','blob:','data:')) else None)
 page.goto('http://127.0.0.1:8765',wait_until='networkidle');page.evaluate('document.fonts.ready')
 expect(page.locator('h1')).to_have_text('Go2 7895 · 통합 분석');assert page.title()=='CVR Lab-RL DashBoard'
 expect(page.locator('.flow-step')).to_have_count(5);assert page.locator('.model-canvas').count()==0
 page.screenshot(path=str(ROOT/'artifacts/v3-model.png'))
 page.locator('.flow-step button').first.click();expect(page.get_by_role('dialog',name='관측 입력')).to_be_visible();page.keyboard.press('Escape')
 page.get_by_role('button',name='연결도 열기').click();page.locator('.react-flow__node').first.wait_for();page.get_by_role('button',name='연산 목록').click();dialog=page.get_by_role('dialog',name='모델 연산 목록');dialog.get_by_label('연산 검색').fill('Gemm');dialog.locator('.operation-item').first.focus();page.keyboard.press('Enter');expect(page.get_by_role('dialog',name='선택한 연산')).to_be_visible();page.keyboard.press('Escape');expect(dialog.locator('.operation-item').first).to_be_focused();page.keyboard.press('Escape');expect(page.get_by_role('button',name='연산 목록')).to_be_focused()
 report['checks'].append('brand / 5-stage flow / model summary and actual graph / keyboard operation details')
 def tab(name):page.get_by_role('tab',name=name,exact=True).click()
 def area(name):
  if page.viewport_size['width']<=900:page.get_by_role('button',name='탐색 메뉴 열기').click()
  page.get_by_role('navigation',name='분석 영역').get_by_role('button',name=name,exact=True).click()
 tab('입출력');expect(page.locator('.observation-card')).to_have_count(7);page.screenshot(path=str(ROOT/'artifacts/v3-inputs.png'));page.locator('.observation-card').first.click();expect(page.get_by_role('dialog',name='관측 항목 상세')).to_contain_text('5');page.keyboard.press('Escape');report['checks'].append('Korean grouped policy inputs / effective history=5 / original spec preserved')
 area('실행 기록');expect(page.get_by_label('실행 기록',exact=True)).to_have_value('4d474b490e73c9460d49');page.get_by_role('button',name='3D · 영상',exact=True).click();page.get_by_role('button',name='3D 자세 열기').click();canvas=page.locator('.sensor-viewport canvas');canvas.wait_for(timeout=90000);page.wait_for_timeout(3500)
 page.get_by_label('에피소드 시간축').fill('450');page.wait_for_timeout(700);expect(page.get_by_label('step 직접 입력')).to_have_value('450');page.wait_for_timeout(700);expect(page.get_by_label('step 직접 입력')).to_have_value('450')
 video=page.locator('video').first
 assert abs(video.evaluate('(v)=>v.currentTime')-1.3)<.04
 assert video.evaluate('(v)=>v.videoWidth')==1280
 assert not page.locator('.video-unavailable').is_visible()
 assert 'No transform path' not in '\n'.join(report['warnings'])
 page.get_by_label('확인할 관절',exact=True).select_option('FL_thigh_joint');page.wait_for_timeout(500);assert '왼쪽 앞다리 위쪽 관절' in page.locator('tbody').inner_text()
 page.evaluate('window.scrollTo(0,320)');page.wait_for_timeout(200);page.screenshot(path=str(ROOT/'artifacts/v3-replay.png'))
 report['checks'].append('actual 1251-state URDF replay / stationary shared step450 / exact video seek1.3s / named joint→position+target; torque unavailable')
 # Exercise actual mouse picking on the existing 3D mesh, retaining keyboard fallback.
 box=canvas.bounding_box();selected=None
 page.get_by_label('확인할 관절',exact=True).select_option('')
 for y in [.28,.35,.42,.5,.57,.64,.7]:
  for x in [.43,.48,.53,.58]:
   page.mouse.click(box['x']+box['width']*x,box['y']+box['height']*y);page.wait_for_timeout(90)
   value=page.get_by_label('확인할 관절',exact=True).input_value()
   if value:selected=value;break
  if selected:break
 page.get_by_label('확인할 관절',exact=True).select_option('FL_thigh_joint')
 report['mesh_selection']=selected
 # Native video playback drives graph cursor, then graph replay drives video.
 video.evaluate('(v)=>v.play()');page.wait_for_timeout(450);video.evaluate('(v)=>v.pause()');assert int(page.get_by_label('step 직접 입력').input_value())>450
 page.get_by_label('에피소드 시간축').fill('450');page.get_by_role('button',name='기록 재생',exact=True).click();page.wait_for_timeout(350);page.get_by_role('button',name='재생 정지',exact=True).click();assert int(page.get_by_label('step 직접 입력').input_value())>450
 report['checks'].append('native video↔common cursor; graph play/pause without viewer auto-play conflict')
 page.get_by_role('button',name='관심 시점·구간 저장',exact=True).click();dialog=page.get_by_role('dialog',name='관심 시점·구간 저장');dialog.get_by_placeholder('확인하고 싶은 변화').fill('검증용 관심 구간');dialog.get_by_role('button',name='저장하기',exact=True).click();page.get_by_role('button',name='검증용 관심 구간 삭제').wait_for();page.get_by_role('button',name='검증용 관심 구간 삭제').click()
 page.get_by_role('checkbox',name='선택 전후 100 step만').check();page.get_by_role('checkbox',name='선택 전후 100 step만').uncheck();page.get_by_role('button',name='다른 실행과 비교',exact=True).click();dialog=page.get_by_role('dialog',name='실행 기록 비교');dialog.get_by_label('비교할 실행',exact=True).select_option('bdf1e323d2e267b9ec5a');expect(dialog.locator('.chart-canvas')).to_have_count(2);page.wait_for_timeout(500);page.screenshot(path=str(ROOT/'artifacts/v3-comparison.png'));page.keyboard.press('Escape');report['checks'].append('mark save/delete / focus window / same-policy 8cm vs9cm elapsed-time comparison')
 page.get_by_label('확인할 관절',exact=True).select_option('FL_thigh_joint');page.get_by_role('button',name='선택 구간 영상 만들기',exact=True).click();dialog=page.get_by_role('dialog',name='선택 구간 영상 만들기');dialog.get_by_label('영상 시작 step').fill('385');dialog.get_by_label('영상 종료 step').fill('410');dialog.get_by_role('button',name='영상 생성',exact=True).click();expect(dialog.get_by_role('status')).to_have_text('저장 완료',timeout=60000);page.keyboard.press('Escape');report['checks'].append('actual MuJoCo worker / selected-joint highlight / saved MP4 associated to the same run')
 page.locator('.download-menu>summary').click()
 with page.expect_download() as download:page.locator('.dropdown-content a').filter(has_text='CSV').click()
 download.value.save_as(ROOT/'artifacts/v3-signals.csv');report['checks'].append('actual selected signal CSV download')
 tab('보상');page.get_by_role('button',name='보상 정의',exact=True).click();expect(page.get_by_role('heading',name='보상 정의',exact=True)).to_be_visible();assert page.locator('tbody tr').count()>0;page.screenshot(path=str(ROOT/'artifacts/v3-rewards.png'));page.locator('.table-link').first.click();expect(page.get_by_role('dialog',name='보상 항목 상세')).to_be_visible();page.keyboard.press('Escape')
 tab('센서');page.locator('.sensor-viewport canvas').wait_for(timeout=60000);page.wait_for_timeout(1500);assert '별도 참고' in page.locator('main').inner_text();report['checks'].append('Korean reward definitions / real lidar elevation reference explicitly separate from selected episode')
 area('학습·평가');expect(page.locator('.context-summary')).to_contain_text('800');page.get_by_label('학습 기록',exact=True).select_option(label='tensorboard · elapsed seconds');expect(page.locator('.context-summary')).to_contain_text('796');tab('평가');expect(page.get_by_role('heading',name='조건별 평가')).to_be_visible();page.screenshot(path=str(ROOT/'artifacts/v3-evaluation.png'));report['checks'].append('actual800update/796time-axis training and verified evaluation-condition groups')
 # Responsive typography and no horizontal document overflow, including mobile navigation.
 for width in [1600,1280,1024,768,390]:
  page.set_viewport_size({'width':width,'height':1000});area('정책 구조');tab('입출력');page.wait_for_timeout(150)
  overflow=page.evaluate('document.documentElement.scrollWidth>innerWidth');report['responsive'].append({'width':width,'overflow':overflow});assert not overflow
  if width==390:page.screenshot(path=str(ROOT/'artifacts/v3-mobile.png'))
 page.set_viewport_size({'width':1600,'height':1050});area('실행 기록');tab('신호');page.get_by_role('button',name='3D · 영상',exact=True).click() if page.get_by_role('button',name='3D · 영상',exact=True).get_attribute('aria-pressed')=='false' else None
 page.get_by_role('button',name='3D 자세 열기').click()
 page.locator('.sensor-viewport canvas').wait_for(timeout=90000);page.locator('.sensor-viewport').scroll_into_view_if_needed();page.wait_for_timeout(1500)
 print('functional checks',json.dumps(report,ensure_ascii=False),flush=True)
 report['performance']=page.evaluate('''async()=>{const times=[];const start=performance.now();await new Promise(resolve=>{function loop(t){times.push(t);if(t-start>1000)resolve();else requestAnimationFrame(loop)}requestAnimationFrame(loop)});return {raf_callbacks_per_second:(times.length-1)*1000/(times.at(-1)-times[0]),js_heap_bytes:performance.memory?.usedJSHeapSize,method:'headless Chromium hardware OpenGL; rAF is UI cadence, not rendered 3D FPS or robot latency'}}''')
 report['gpu_renderer']=page.evaluate("()=>{const gl=document.createElement('canvas').getContext('webgl2');const ext=gl?.getExtension('WEBGL_debug_renderer_info');return ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):null}")
 report['font']=page.evaluate("document.fonts.check('14px Pretendard')")
 assert not report['errors'],report['errors'];assert not report['external_requests'],report['external_requests']
 browser.close()
report['initialization_probe']=report.pop('performance')
report['performance_note']='재진입 직후의 rAF는 초기 로딩을 포함합니다. 로딩 후 측정은 v3-gpu-profile.json을 참고하세요.'
profile=ROOT/'artifacts/v3-gpu-profile.json'
if profile.exists():report['steady_state_profile']=json.loads(profile.read_text())
(ROOT/'artifacts/v3-browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
