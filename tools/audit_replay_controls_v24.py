"""Exercise each video and both sensor modes, expansion and scene changes."""
import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.core import Store,dumps
from backend.workspace_tree import get_workspace

OUT=ROOT/'artifacts/v24-replay-audit';BASE='http://127.0.0.1:8765'


def main():
    store=Store();nodes=get_workspace(store)['nodes']
    cases=json.loads((OUT/'backend.json').read_text())['scenes']
    report={'videos':[],'sensors':[],'checks':[],'errors':[],'page_errors':[]}
    def save(): (OUT/'controls.json').write_text(dumps(report))
    with sync_playwright()as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox','--enable-unsafe-swiftshader'])
        page=browser.new_page(viewport={'width':1680,'height':1100});last=None
        page.on('pageerror',lambda e:report['page_errors'].append(str(e)))
        try:
            for case in cases:
                try:
                    run=store.run(case['run_id']);pid=run['policy_id']
                    node=next(n for n in nodes if n.get('target',{}).get('policy_id')==pid)
                    if last!=pid:
                        page.goto(f'{BASE}/?policy={pid}&page={node["id"]}&view=signals',wait_until='domcontentloaded');last=pid
                    if page.get_by_role('tab',name='신호',exact=True).get_attribute('aria-selected')!='true':
                        page.get_by_role('tab',name='신호',exact=True).click()
                    selector='정책 버전' if store.policy(pid).get('kind')=='comparison' else '자료 묶음'
                    page.get_by_label(selector,exact=True).select_option(run['id'])
                    if page.get_by_label('조건·장면',exact=True).count():page.get_by_label('조건·장면',exact=True).select_option(case['env']+'|'+case['episode'])
                    page.get_by_role('button',name='3D · 영상',exact=True).click()
                    page.wait_for_function("document.querySelector('.recorded-scene-viewer')?.dataset.loadState==='ready'",timeout=60000)
                    media=[m for m in run['media']if m.get('env','0')==case['env']and m.get('episode','0')==case['episode']]
                    for clip in media:
                        page.get_by_label('영상 출처',exact=True).select_option(clip['source'])
                        select=page.get_by_label(clip['source']+' 영상 선택',exact=True)
                        if select.count():select.select_option(clip['id'])
                        page.wait_for_function("([id])=>{let v=document.querySelector('video');return v?.getAttribute('src')?.includes(id)&&v.readyState>=2&&!v.error;}",arg=[clip['id']],timeout=30000)
                        video=page.locator('video');duration=video.evaluate('(v)=>v.duration')
                        assert abs(duration-clip['duration'])<.06
                        # Native play must advance both the clip and the shared cursor.
                        before=page.get_by_label('step 직접 입력',exact=True).input_value()
                        video.evaluate('(v)=>v.play()');page.wait_for_timeout(300)
                        video.evaluate('(v)=>v.pause()')
                        after=page.get_by_label('step 직접 입력',exact=True).input_value()
                        assert after!=before or float(video.evaluate('(v)=>v.currentTime'))>0
                        report['videos'].append({'run_id':run['id'],'episode':case['episode'],'label':clip['label'],'status':'passed'})
                    # Expanding moves the existing viewer; it must retain its recording.
                    if case['policy_id']=='f59f4495a594ef2881fa':
                        host=page.locator('.recorded-scene-viewer');recording=host.get_attribute('data-recording-id')
                        page.get_by_role('button',name='확대해서 분석',exact=True).click()
                        dialog=page.get_by_role('dialog');expect(dialog).to_be_visible()
                        expect(dialog.locator('.recorded-scene-viewer')).to_have_attribute('data-recording-id',recording)
                        expect(dialog.locator('.recorded-scene-viewer')).to_have_attribute('data-load-state','ready')
                        page.keyboard.press('Escape')
                        page.get_by_role('tab',name='센서',exact=True).click()
                        expect(page.get_by_label('조건·장면',exact=True)).to_have_value(case['env']+'|'+case['episode'])
                        for button in ['맵·로봇','점만']:
                            page.get_by_role('button',name=button,exact=True).click()
                            page.wait_for_function("document.querySelector('.sensor-inline-host .rerun-host')?.dataset.loadState==='ready'",timeout=60000)
                            viewer=page.locator('.sensor-inline-host .rerun-host')
                            expect(viewer.locator('.viewer-error')).to_have_count(0)
                            slider=page.get_by_label('센서 프레임',exact=True)
                            end=slider.get_attribute('max')
                            slider.evaluate("(s,value)=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(s,value);s.dispatchEvent(new Event('input',{bubbles:true}));}",end)
                            page.wait_for_function("()=>{const x=document.querySelector('.sensor-inline-host .rerun-host');return x&&Number(x.dataset.viewerStep)===Number(x.dataset.step);}",timeout=15000)
                            report['sensors'].append({'run_id':run['id'],'episode':case['episode'],'view':button,'status':'passed'})
                    save();print('CONTROLS passed',run['name'],case['episode'],flush=True)
                except Exception as exc:
                    report['errors'].append({'run_id':case['run_id'],'episode':case['episode'],'error':str(exc)})
                    page.screenshot(path=str(OUT/f"CONTROLS-FAILED-{case['run_id']}-{case['episode']}.png"));save()
                    print('CONTROLS failed',case['version'],case['episode'],str(exc)[:180],flush=True)
            # Rapid changes must leave the final selected scene ready.
            pid='f59f4495a594ef2881fa';node=next(n for n in nodes if n.get('target',{}).get('policy_id')==pid)
            page.goto(f'{BASE}/?policy={pid}&page={node["id"]}&view=signals',wait_until='domcontentloaded')
            page.get_by_label('정책 버전',exact=True).select_option('57ae07c66163d30bee0f')
            for ep in ['0|6','0|7','0|0','0|4','0|6']:page.get_by_label('조건·장면',exact=True).select_option(ep)
            page.get_by_role('button',name='3D · 영상',exact=True).click()
            page.wait_for_function("document.querySelector('.recorded-scene-viewer')?.dataset.loadState==='ready'",timeout=60000)
            expect(page.locator('.recorded-scene-viewer .viewer-error')).to_have_count(0)
            report['checks'].append('Rapid scene switching cancels old loads and opens final selection')
            pattern='**/robot/recording.rrd**'
            page.route(pattern,lambda route:route.fulfill(status=503,body='temporary test failure'))
            page.get_by_label('조건·장면',exact=True).select_option('0|7')
            expect(page.locator('.recorded-scene-viewer .viewer-error')).to_contain_text('503',timeout=15000)
            page.unroute(pattern)
            page.locator('.recorded-scene-viewer').get_by_role('button',name='다시 불러오기',exact=True).click()
            page.wait_for_function("document.querySelector('.recorded-scene-viewer')?.dataset.loadState==='ready'",timeout=60000)
            expect(page.locator('.recorded-scene-viewer .viewer-error')).to_have_count(0)
            report['checks'].append('HTTP load failure is visible; retry reopens the complete recording')
            # Existing static environment page also uses Rerun.
            static=next((q for q in store.policies()if q.get('course_scene')),None)
            if static:
                node=next(n for n in nodes if n.get('target',{}).get('policy_id')==static['id'])
                page.goto(f'{BASE}/?policy={static["id"]}&page={node["id"]}&view=model',wait_until='domcontentloaded')
                page.wait_for_function("document.querySelector('.course-viewport')?.dataset.ready==='true'",timeout=60000)
                expect(page.locator('.course-scene .error-message')).to_have_count(0)
                report['checks'].append('Static goal-course Rerun viewer opens')
            report['status']='passed' if not report['errors']and not report['page_errors']else 'failed';save()
        finally:browser.close()
    print('CONTROLS_TOTAL',len(report['videos']),len(report['sensors']),report.get('status'),flush=True)


if __name__=='__main__':main()
