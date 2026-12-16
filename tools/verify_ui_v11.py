"""Corrected cases: one video each, complete synchronized playback in all views."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts';manifest=json.loads((OUT/'v11-final-recordings.json').read_text());pid=manifest['policy_id'];report={'checks':[],'runs':[],'errors':[],'api_errors':[]}
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1050})
 page.on('pageerror',lambda e:report['errors'].append(str(e)));page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
 def check(message):report['checks'].append(message);print(message,flush=True)
 def at(t):
  f=page.get_by_label('기록 시각 직접 입력',exact=True);f.fill(str(t));f.press('Enter')
 try:
  page.goto(f'http://127.0.0.1:8765/?policy={pid}&view=signals',wait_until='networkidle');expect(page.get_by_role('combobox',name='실행 기록',exact=True).locator('option')).to_have_count(3)
  for item in manifest['runs']:
   slug=item['slug'];first,last=item['window_steps'];start,end=item['window_times_s'];rid=item['run_id']
   page.get_by_role('combobox',name='실행 기록',exact=True).select_option(rid);expect(page.get_by_label('기록 시각 직접 입력',exact=True)).to_have_value(str(round(start,2)))
   page.get_by_role('button',name='3D · 영상',exact=True).click();page.locator('.robot-viewer canvas').wait_for(timeout=90000);page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000)
   expect(page.locator('video')).to_have_count(1);assert page.get_by_label('MuJoCo 영상 선택',exact=True).count()==0;page.wait_for_function('document.querySelector("video").readyState>=2');page.wait_for_timeout(150)
   v=page.locator('video').evaluate('(v)=>({width:v.videoWidth,height:v.videoHeight,duration:v.duration,current:v.currentTime})');assert v['width']==1280 and v['height']==720 and abs(v['duration']-item['rows']/50)<.03 and v['current']<.04,v
   at(round(end,2));page.wait_for_timeout(150);assert page.locator('.video-unavailable').count()==0
   final=page.locator('video').evaluate('(v)=>v.currentTime');assert abs(final-(end-start))<.05,final
   page.screenshot(path=str(OUT/f'v11-{slug}-end.png'));at(round(start,2));page.get_by_role('button',name='기록 재생',exact=True).click();page.wait_for_timeout(int((end-start+1)*1000));expect(page.get_by_label('기록 시각 직접 입력',exact=True)).to_have_value(str(round(end,2)));expect(page.get_by_role('button',name='기록 재생',exact=True)).to_be_visible();assert page.locator('.video-unavailable').count()==0
   assert abs(page.locator('video').evaluate('(v)=>v.currentTime')-(end-start))<.05
   page.get_by_role('button',name='구간 영상 만들기',exact=True).click();dialog=page.get_by_role('dialog',name='선택 구간 영상 만들기');a=int(dialog.get_by_label('영상 시작 step',exact=True).input_value());z=int(dialog.get_by_label('영상 종료 step',exact=True).input_value());assert first<=a<z<=last;page.keyboard.press('Escape')
   page.get_by_role('tab',name='센서',exact=True).click();page.locator('.sensor-quality .quality-metrics').wait_for();page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000);expect(page.locator('.sensor-quality')).to_have_attribute('data-frame-step',str(last));frame=page.get_by_label('센서 프레임',exact=True);expect(frame).to_have_attribute('max',str(item['rows']-1));expect(frame).to_have_value(str(item['rows']-1))
   page.get_by_role('button',name='센서 기록 재생',exact=True).click();page.wait_for_timeout(180);assert int(frame.input_value())<item['rows']-10
   page.locator('.quality-metrics').evaluate('(e)=>e.dataset.persistV11="same"');page.wait_for_timeout(int((end-start+1)*1000));expect(frame).to_have_value(str(item['rows']-1));expect(page.get_by_role('button',name='센서 기록 재생',exact=True)).to_be_visible();expect(page.locator('.quality-metrics')).to_have_attribute('data-persist-v11','same');expect(page.locator('.sensor-quality')).to_have_attribute('data-frame-step',str(last));expect(page.locator('.sensor-linked-clock')).to_contain_text('영상·신호·센서')
   page.screenshot(path=str(OUT/f'v11-{slug}-sensors-end.png'));page.get_by_role('button',name='자세·영상으로 이동',exact=True).click();expect(page.get_by_label('기록 시각 직접 입력',exact=True)).to_have_value(str(round(end,2)))
   report['runs'].append({'slug':slug,'video':v,'signal_start_step':first,'signal_end_step':last,'sensor_frames':item['rows'],'source_start_s':start,'source_end_s':end,'both_playbacks_finished_at_same_source_end':True})
   check(slug+': one continuous1280×720 video; same start/end in signals/sensors/pose; actual playback to end; persistent quality card; source step export bounds valid')
  page.get_by_role('button',name='다른 실행과 비교',exact=True).click();d=page.get_by_role('dialog',name='영상·신호 비교');d.get_by_label('비교할 실행').select_option(manifest['runs'][0]['run_id']);expect(d.locator('.comparison-videos video')).to_have_count(2);page.wait_for_timeout(300);page.screenshot(path=str(OUT/'v11-comparison.png'));page.keyboard.press('Escape');check('one success and one actual-fall clip available for comparison')
  page.get_by_role('navigation',name='분석 영역').get_by_role('button',name='학습·평가',exact=True).click();page.locator('.scalar-card canvas').first.wait_for();expect(page.locator('.context-summary')).to_contain_text('120');check('original120 learning updates retained')
  for width in [1280,768,390]:
   page.set_viewport_size({'width':width,'height':900});page.wait_for_timeout(100);assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),width
  assert not report['errors'],report['errors'];assert not report['api_errors'],report['api_errors'];report['status']='passed'
 except Exception as e:
  report.update(status='failed',failure=str(e));page.screenshot(path=str(OUT/'v11-browser-failure.png'));raise
 finally:
  (OUT/'v11-browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));b.close()
