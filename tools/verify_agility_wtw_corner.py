"""Verify the two newly registered archived trials in the real dashboard."""
import json
from pathlib import Path
import sys
import urllib.request

from playwright.sync_api import sync_playwright,expect
from rerun.chunk import RrdReader
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.core import Store,digest,dumps
from backend.robot import build_robot_rrd
from backend.workspace_tree import get_workspace

STUDY=ROOT/'data/studies/agility-wtw39-38-20261113'
OUT=ROOT/'artifacts/agility-wtw39-38-20261113';OUT.mkdir(parents=True,exist_ok=True)
registered=json.loads((STUDY/'REGISTERED.json').read_text())


def main():
    store=Store();pid=registered['policy_id'];run=store.run(registered['run_id']);report={'checks':[],'errors':[],'scenes':[]}
    assert len(store.runs(pid))==1 and len(run['episodes'])==2
    tree=get_workspace(store);page=next(n for n in tree['nodes']if n['id']==registered['page_id'])
    assert page['parent_id']==registered['folder_id']
    before=json.loads((STUDY/'WORKSPACE_BEFORE.json').read_text());after={n['id']:n for n in tree['nodes']}
    assert all(after[n['id']]==n for n in before['nodes'])
    for ep in run['episodes']:
        clip=next(m for m in run['media']if m['episode']==ep['episode'])
        assert clip['validation']['decoded_frames']==ep['count']
        assert digest(Path(clip['file']['path']))==clip['file']['sha256']==clip['video_sha256']
        recording=build_robot_rrd(store,run['id'],'0',ep['episode']);RrdReader(recording).store()
    report['checks'].append('One new page in the requested folder; existing pages unchanged; both clips decode and 3D files finalize')
    with sync_playwright()as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox','--enable-unsafe-swiftshader'])
        page=browser.new_page(viewport={'width':1680,'height':1100});page.on('pageerror',lambda e:report['errors'].append(str(e)))
        try:
            page.goto(registered['url'],wait_until='domcontentloaded')
            expect(page.locator('h1')).to_have_text('사족보행 · L자 코너 39cm / 38cm',timeout=30000)
            page.get_by_role('button',name='3D · 영상',exact=True).click()
            for ep in run['episodes']:
                page.get_by_label('조건·장면',exact=True).select_option('0|'+ep['episode'])
                page.wait_for_function("document.querySelector('video')?.readyState>=2 && document.querySelector('.recorded-scene-viewer')?.dataset.loadState==='ready'",timeout=60000)
                expect(page.locator('.viewer-error')).to_have_count(0)
                assert float(page.locator('.recorded-scene-viewer').get_attribute('data-time-max'))==ep['count']-1
                mid=ep['count']//2;page.get_by_label('step 직접 입력',exact=True).fill(str(mid))
                page.wait_for_function("([step])=>Math.abs(document.querySelector('video').currentTime-step/10)<.04 && Number(document.querySelector('.recorded-scene-viewer')?.dataset.viewerStep)===step",arg=[mid],timeout=15000)
                page.wait_for_timeout(250)
                page.screenshot(path=str(OUT/('39cm-success.png'if ep['episode']=='0'else '38cm-contact.png')),full_page=True)
                report['scenes'].append({'episode':ep['episode'],'label':ep['label'],'frames':ep['count'],
                                        'video_duration':page.locator('video').evaluate('(v)=>v.duration'),'synchronized_step':mid})
            expect(page.locator('.notice').filter(has_text='낙상 실패로 표시하지 않습니다')).to_be_visible()
            page.get_by_label('확인할 부위',exact=True).select_option('RR_thigh_joint')
            page.wait_for_function("document.querySelector('.recorded-scene-viewer')?.dataset.highlightJoint==='RR_thigh_joint'",timeout=15000)
            page.get_by_role('button',name='확대해서 분석',exact=True).click()
            dialog=page.get_by_role('dialog');expect(dialog).to_be_visible()
            dialog.get_by_label('조건·장면',exact=True).select_option('0|0')
            page.wait_for_function("document.querySelector('.recorded-scene-viewer')?.dataset.loadState==='ready'",timeout=60000)
            expect(dialog.get_by_label('조건·장면',exact=True)).to_have_value('0|0')
            page.keyboard.press('Escape');report['checks'].append('Both clips load, seek with 3D/signals; contact reason, selected thigh highlight and expanded scene switching work')
            page.get_by_role('button',name='학습·평가',exact=True).click()
            expect(page.get_by_text('WTW 사족보행 · L자 코너 폭별 완주율',exact=True)).to_be_visible()
            page.wait_for_function("document.querySelector('.figure-image img')?.complete && document.querySelector('.figure-image img')?.naturalWidth>0",timeout=30000)
            assert not report['errors'],report['errors'];report['status']='passed'
        finally:
            (OUT/'validation.json').write_text(dumps(report));browser.close()
    print(dumps(report))


if __name__=='__main__':main()
