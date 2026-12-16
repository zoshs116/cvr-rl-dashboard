"""Final UI checks for failed-load recovery and visible joint highlighting."""
from pathlib import Path
import io
import json
import sys
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.core import Store,dumps
from backend.workspace_tree import get_workspace

OUT=ROOT/'artifacts/v24-replay-audit'


def main():
    report={'checks':[],'errors':[]};pid='f59f4495a594ef2881fa'
    with sync_playwright()as p:
        b=p.chromium.launch(headless=True,args=['--no-sandbox','--enable-unsafe-swiftshader'])
        page=b.new_page(viewport={'width':1680,'height':1100});page.on('pageerror',lambda e:report['errors'].append(str(e)))
        try:
            page.goto(f'http://127.0.0.1:8765/?policy={pid}&page=policy-{pid}&view=signals',wait_until='domcontentloaded')
            page.get_by_label('정책 버전',exact=True).select_option('57ae07c66163d30bee0f')
            page.get_by_role('button',name='3D · 영상',exact=True).click()
            for ep in ['0|6','0|7','0|0','0|4','0|6']:page.get_by_label('조건·장면',exact=True).select_option(ep)
            page.wait_for_function("document.querySelector('.recorded-scene-viewer')?.dataset.loadState==='ready'",timeout=60000)
            expect(page.locator('.recorded-scene-viewer .viewer-error')).to_have_count(0)
            report['checks'].append('rapid scene changes reach final selected scene')
            pattern='**/robot/recording.rrd**'
            page.route(pattern,lambda r:r.fulfill(status=503,body='temporary audit failure'))
            page.get_by_label('조건·장면',exact=True).select_option('0|7')
            expect(page.locator('.recorded-scene-viewer .viewer-error')).to_contain_text('503',timeout=15000)
            page.unroute(pattern)
            page.locator('.recorded-scene-viewer').get_by_role('button',name='다시 불러오기',exact=True).click()
            page.wait_for_function("document.querySelector('.recorded-scene-viewer')?.dataset.loadState==='ready'",timeout=60000)
            expect(page.locator('.recorded-scene-viewer .viewer-error')).to_have_count(0)
            report['checks'].append('HTTP failure is shown and retry successfully reopens the scene')
            page.get_by_label('step 직접 입력',exact=True).fill('775')
            page.get_by_label('확인할 부위',exact=True).select_option('__body__')
            page.wait_for_function("document.querySelector('.recorded-scene-viewer')?.dataset.highlightJoint==='__body__'",timeout=15000)
            page.wait_for_timeout(300)
            image=np.asarray(Image.open(io.BytesIO(page.locator('.recorded-scene-viewer .sensor-viewport').screenshot())).convert('RGB'))
            orange=(image[:,:,0]>160)&(image[:,:,1]>55)&(image[:,:,1]<190)&(image[:,:,2]<100)&(image[:,:,0]>image[:,:,1]*1.2)
            assert orange.sum()>40
            report['checks'].append('selected body visibly turns orange; joint inspection remains linked')
            page.get_by_role('button',name='확대해서 분석',exact=True).click();dialog=page.get_by_role('dialog')
            expect(dialog.locator('.recorded-scene-viewer')).to_have_attribute('data-load-state','ready')
            page.screenshot(path=str(OUT/'final-expanded.png'));page.keyboard.press('Escape')
            store=Store();static=next((q for q in store.policies()if q.get('course_scene')),None)
            if static:
                node=next(n for n in get_workspace(store)['nodes']if n.get('target',{}).get('policy_id')==static['id'])
                page.goto(f'http://127.0.0.1:8765/?policy={static["id"]}&page={node["id"]}&view=model',wait_until='domcontentloaded')
                page.wait_for_function("document.querySelector('.course-viewport')?.dataset.ready==='true'",timeout=60000)
                expect(page.locator('.course-scene .error-message')).to_have_count(0)
                page.wait_for_timeout(300);page.screenshot(path=str(OUT/'static-course.png'))
                report['checks'].append('static goal-course Rerun view opens')
            assert not report['errors'],report['errors'];report['status']='passed'
        finally:
            (OUT/'final-smoke.json').write_text(dumps(report));b.close()
    print(dumps(report))


if __name__=='__main__':main()
