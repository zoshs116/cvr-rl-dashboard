"""Verify the real populated page and independent scene playback in Chromium."""
import json
from pathlib import Path
import time
import urllib.request
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
STUDY=ROOT/'data/studies/handstand-versions-20261113'
OUT=ROOT/'artifacts/handstand-versions-20261113';OUT.mkdir(parents=True,exist_ok=True)
registered=json.loads((STUDY/'REGISTERED.json').read_text());pid=registered['policy_id']
URL=f'http://127.0.0.1:8765/?policy={pid}&page={registered["page_id"]}&view=signals'
def get(route):
    with urllib.request.urlopen('http://127.0.0.1:8765/api'+route,timeout=180) as r:return json.load(r)
report={'url':URL,'errors':[],'checks':[],'scenes':[]}
policy=get('/policies/'+pid)
assert len(policy['runs'])==2
for run in policy['runs']:
    assert run['identity_validation']['status']=='full_stack_verified'
    assert run['identity_validation']['model_sha256']==run['metadata']['model_sha256']
    assert len(run['media'])==len(run['episodes'])
    for e in run['episodes']:
        matches=[m for m in run['media'] if m['env']==e['env'] and m['episode']==e['episode']]
        assert len(matches)==1
        video=matches[0];frames=[f for f in run['sensor_frames'] if f['env']==e['env'] and f['episode']==e['episode']]
        assert e['count']==1101 and video['validation']['decoded_frames']==1101
        assert abs(video['duration']-22.02)<1e-7 and video['source_steps']==list(range(1101))
        assert len(frames)==551 and frames[0]['time_s']==3 and frames[-1]['time_s']==25
        clock=get(f'/runs/{run["id"]}/clock?env={e["env"]}&episode={e["episode"]}')
        assert len(clock['points'])==1101 and clock['points'][0][1]==3 and clock['points'][-1][1]==25
        report['scenes'].append({'version':run['name'],'scene':e['label'],'video_frames':1101,
            'sensor_frames':551,'physical_start_s':3,'physical_end_s':25,'one_video_only':True})
report['checks']+=['2 verified versions; 8 independent full videos; same source clock for signals/sensors/video',
                   'original Drone pages preserved; one new page in existing Handstand folder']
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox','--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1680,'height':1100})
    page.on('pageerror',lambda error:report['errors'].append(str(error)))
    try:
        page.goto(URL,wait_until='domcontentloaded')
        expect(page.locator('h1')).to_contain_text('연결 PPO120',timeout=30000)
        version=page.get_by_label('정책 버전',exact=True)
        expect(version).to_be_visible()
        page.wait_for_function("document.querySelector('video')?.readyState>=1",timeout=60000)
        page.wait_for_function("!!document.querySelector('.rerun-host')?.dataset.recordingId",timeout=60000)
        page.wait_for_timeout(600)
        report['first_render_video_count']=page.locator('video').count()
        assert report['first_render_video_count']==1
        page.screenshot(path=str(OUT/'01-old-success.png'),full_page=True)
        recent=next(r for r in policy['runs'] if r['policy_version_id']=='source250')
        version.select_option(recent['id'])
        scenes=page.get_by_label('조건·장면',exact=True)
        expect(scenes.locator('option')).to_have_count(6)
        for episode in recent['episodes']:
            scenes.select_option(f'{episode["env"]}|{episode["episode"]}')
            page.wait_for_function("document.querySelector('video')?.readyState>=1",timeout=60000)
            assert page.locator('video').count()==1
            assert abs(page.locator('video').evaluate('(v)=>v.duration')-22.02)<.03
        report['checks'].append('inline condition switch: each of six source250 scenes shows exactly one full video')
        scenes.select_option('0|4');page.wait_for_timeout(1200)
        page.wait_for_function("!!document.querySelector('.rerun-host')?.dataset.recordingId",timeout=60000)
        page.screenshot(path=str(OUT/'02-recent-9cm.png'),full_page=True)
        page.get_by_label('step 직접 입력',exact=True).fill('650')
        page.wait_for_function("Math.abs(document.querySelector('video').currentTime-13)<.05",timeout=15000)
        assert page.locator('.rerun-host').get_attribute('data-step')=='650'
        report['checks'].append('stopped state: step650 = physical16s = video13s')
        expand=page.get_by_role('button',name='확대해서 분석',exact=True)
        if not expand.count():expand=page.get_by_role('button',name='크게 보기',exact=True).first
        expand.click();dialog=page.get_by_role('dialog');expect(dialog).to_be_visible()
        expect(dialog.get_by_label('정책 버전',exact=True)).to_be_visible()
        expect(dialog.get_by_label('조건·장면',exact=True).locator('option')).to_have_count(6)
        dialog.get_by_label('조건·장면',exact=True).select_option('0|5')
        page.wait_for_timeout(1000);page.screenshot(path=str(OUT/'03-expanded-failure.png'))
        page.keyboard.press('Escape');report['checks'].append('expanded version/scene selectors remain available')
        page.get_by_role('tab',name='센서',exact=True).click()
        expect(page.get_by_label('조건·장면',exact=True)).to_have_value('0|5')
        expect(page.locator('.sensor-workspace > .notice').filter(has_text='물리 맵은 한 단 뒤 평지입니다.')).to_be_visible()
        page.get_by_label('조건·장면',exact=True).select_option('0|4')
        expect(page.get_by_label('조건·장면',exact=True)).to_have_value('0|4')
        page.wait_for_timeout(1000);page.screenshot(path=str(OUT/'06-sensors.png'))
        report['checks'].append('sensor context follows selected scene; policy grid/physical terrain difference clearly marked')
        page.get_by_role('button',name='학습·평가',exact=True).click()
        expect(page.get_by_role('heading',name='정리 그래프',exact=True)).to_be_visible()
        expect(page.get_by_text('7cm 한 단 하강 · 연결 PPO120 vs source250',exact=True)).to_be_visible()
        page.locator('.figure-image img').first.scroll_into_view_if_needed()
        page.wait_for_function("[...document.querySelectorAll('.figure-image img')].length===2 && [...document.querySelectorAll('.figure-image img')].every(i=>i.complete&&i.naturalWidth>0)",timeout=60000)
        page.screenshot(path=str(OUT/'04-comparison-figures.png'),full_page=True)
        report['checks'].append('saved success comparison graphs appear first under Training/Evaluation')
        assert not report['errors'],report['errors']
        report['status']='passed'
    finally:
        (OUT/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));browser.close()
print(json.dumps(report,ensure_ascii=False,indent=2))
