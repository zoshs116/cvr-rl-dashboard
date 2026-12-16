"""Reproduce usability/consistency gaps; remove only this audit's own mark."""
from pathlib import Path
import json,time
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];manifest=json.loads((ROOT/'artifacts/v11-final-recordings.json').read_text());rid=manifest['runs'][0]['run_id'];fid=manifest['runs'][1]['run_id'];pid=manifest['policy_id'];report={'page_errors':[],'findings':{}};mid=None
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl']);page=b.new_page(viewport={'width':1600,'height':1000});page.on('pageerror',lambda e:report['page_errors'].append(str(e)))
 def at(t):
  f=page.get_by_label('기록 시각 직접 입력',exact=True);f.fill(str(t));f.press('Enter')
 try:
  page.goto(f'http://127.0.0.1:8765/?policy={pid}&view=signals',wait_until='networkidle');page.get_by_role('button',name='3D · 영상',exact=True).click();page.locator('.robot-viewer .viewer-loading').wait_for(state='hidden',timeout=90000);page.wait_for_function('document.querySelector("video").readyState>=2');checks=[]
  for delay in [310,570,930]:
   at(7.78);page.wait_for_timeout(180);page.locator('video').evaluate('(v)=>v.play()');page.wait_for_timeout(delay);pause=page.locator('video').evaluate('(v)=>{v.pause();return v.currentTime}');page.wait_for_timeout(120);actual_video=page.locator('video').evaluate('(v)=>v.currentTime');ui=float(page.get_by_label('기록 시각 직접 입력',exact=True).input_value());checks.append({'delay_ms':delay,'native_pause_video_s':pause,'video_after_pause_s':actual_video,'signal_source_s':ui,'expected_source_s':7.78+round(pause*50)/50,'delta_s':round((7.78+round(pause*50)/50)-ui,4)})
  report['findings']['native_pause_sync']=checks
  page.get_by_role('button',name='확대해서 분석',exact=True).click();d=page.get_by_role('dialog',name='3D 확대 분석',exact=True);d.get_by_label('확인할 부위',exact=True).select_option('FR_calf_joint');d.get_by_label('그래프 배치',exact=True).select_option('1');d.get_by_label('분석 그래프 평활 계수',exact=True).fill('0.25');d.locator('.presentation-navigation select').nth(1).select_option(fid);page.locator('.robot-viewer .viewer-loading').wait_for(state='hidden',timeout=90000);report['findings']['run_switch_display']={'before':{'joint':'FR_calf_joint','columns':'1','smoothing':'0.25'},'after':{'joint':d.get_by_label('확인할 부위',exact=True).input_value(),'columns':d.get_by_label('그래프 배치',exact=True).input_value(),'smoothing':d.get_by_label('분석 그래프 평활 계수',exact=True).input_value()}};page.keyboard.press('Escape')
  page.goto(f'http://127.0.0.1:8765/?policy={pid}&view=io',wait_until='networkidle');report['findings']['deployment_config_hidden']={'missing_notice_visible':page.get_by_text('행동 변환 설정이 연결되지 않았습니다.',exact=True).is_visible(),'joint_order_visible':page.get_by_text('명령이 전달되는 관절 순서',exact=True).count()>0};page.screenshot(path=str(ROOT/'artifacts/v14-policy-io.png'))
  name='검증V14-range-'+str(int(time.time()));response=page.request.post(f'http://127.0.0.1:8765/api/runs/{rid}/marks',data={'step':520,'label':name,'focus':{'fields':['base/vx'],'joint':'FR_calf_joint','range':[8.,9.],'axis':'time'}});assert response.ok;mid=response.json()['id'];page.goto(f'http://127.0.0.1:8765/?policy={pid}&view=signals',wait_until='networkidle');page.get_by_role('button',name='북마크 '+name,exact=True).click();before=float(page.get_by_label('기록 시각 직접 입력',exact=True).input_value());page.get_by_role('button',name='기록 재생',exact=True).click();page.wait_for_timeout(140);after=float(page.get_by_label('기록 시각 직접 입력',exact=True).input_value());page.get_by_role('button',name='재생 정지',exact=True).click();report['findings']['bookmark_range_conflict']={'saved_step':520,'saved_range_s':[8,9],'source_before_play_s':before,'source_after_140ms_s':after}
  page.goto(f'http://127.0.0.1:8765/?policy={pid}&view=sensors',wait_until='networkidle');page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000);page.get_by_role('button',name='점만',exact=True).click();page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000);page.get_by_role('tab',name='신호',exact=True).click();page.get_by_role('tab',name='센서',exact=True).click();page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000);report['findings']['sensor_tab_memory']={'chosen_before':'points','selected_after_tab_return':'scene' if page.get_by_role('button',name='맵·로봇',exact=True).get_attribute('aria-pressed')=='true' else 'points'}
  report['status']='audit_complete'
 except Exception as e:
  report['status']='audit_incomplete';report['error']=str(e);raise
 finally:
  if mid:page.request.delete(f'http://127.0.0.1:8765/api/runs/{rid}/marks/{mid}')
  (ROOT/'artifacts/v14-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False));b.close()
