"""Selected-signal consistency and graphics-unavailable fallback regression."""
import json
import os
from pathlib import Path
from share_audit_config import share_id
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
BASE='https://cvr-rl-share-viewer.vercel.app'
URL=BASE+'/s/'+share_id('record')


def run():
    root=ROOT/'data/shares'
    manifest=json.loads((root/'shares'/share_id('record')/'manifest.json').read_text())
    scene=json.loads((root/manifest['scenes'][0]['data']).read_text())
    (ROOT/'artifacts/share-viewer').mkdir(parents=True,exist_ok=True)
    checks,errors={},[]
    with sync_playwright() as p:
        def setup(browser):
            page=browser.new_page(viewport={'width':1100,'height':700})
            page.on('pageerror',lambda e:errors.append(str(e)))
            if not os.environ.get('CVR_TEST_PUBLIC'):
                # Latest local build at its real origin; only existing public
                # research snapshots are read from the configured R2 Worker.
                def build(route):
                    path=urlsplit(route.request.url).path.removeprefix('/share-viewer')
                    file=ROOT/'share-viewer/dist'/path.lstrip('/')
                    if path.startswith('/s/'):
                        file=ROOT/'share-viewer/dist/index.html'
                    if file.is_file():route.fulfill(path=str(file))
                    else:route.abort()
                page.route(BASE+'/**',build)
            return page

        browser=p.chromium.launch(headless=True,args=['--no-sandbox','--enable-unsafe-swiftshader'])
        page=setup(browser);page.goto(URL)
        page.get_by_role('button',name='영상 보기',exact=True).click()
        f=page.frame_locator('.player-frame')
        f.locator('.movie[data-buffering="false"]').wait_for(timeout=30000)
        part=next(a for a in scene['parts'] if a.get('fields'))
        names=list(part['fields'].values())+part.get('signal_names',[])
        options=f.get_by_label('추가할 신호').locator('option').evaluate_all('(els)=>els.map(e=>e.value)')
        field=next(n for n in names if n in options)
        f.get_by_label('추가할 신호').select_option(field)
        f.get_by_label('관절·몸통 선택').select_option(part['name'])
        checks['joint_change_clears_stale_signal_choice']=f.get_by_label('추가할 신호').input_value()==''
        checks['duplicate_signal_cannot_be_added']=f.get_by_role('button',name='추가',exact=True).is_disabled()
        checks['joint_signals_still_displayed']=f.locator('.signal-row').count()>0
        f.get_by_role('button',name='3D',exact=True).click()
        f.locator('.scene-host[data-ready="true"]').wait_for(timeout=90000)
        checks['supported_webgl_3d_starts']=True
        f.get_by_role('button',name='재생',exact=True).click();page.wait_for_timeout(300)
        f.get_by_role('button',name='일시정지',exact=True).evaluate('e=>e.click()')
        step=int(f.locator('.recording').get_attribute('data-step'))
        page.wait_for_timeout(100)
        checks['supported_3d_signal_time_sync']=abs(float(f.locator('.rerun-canvas').get_attribute('data-viewer-step'))-step)<1
        browser.close()
        print('Signal consistency and supported graphics passed',flush=True)

        browser=p.chromium.launch(headless=True,args=['--no-sandbox','--disable-webgl'])
        page=setup(browser);requests=[];page.on('request',lambda r:requests.append(r.url));page.goto(URL)
        page.get_by_role('button',name='3D 보기',exact=True).click();f=page.frame_locator('.player-frame')
        f.locator('.scene-status[role="alert"]').wait_for(timeout=15000)
        checks['unsupported_graphics_play_disabled']=f.get_by_role('button',name='재생',exact=True).is_disabled()
        checks['unsupported_graphics_message']='3D 그래픽을 사용할 수 없어요' in f.locator('.scene-status[role="alert"]').inner_text()
        checks['unsupported_graphics_skips_wasm_and_rrd']=not any('.wasm' in u or '.rrd' in u for u in requests)
        f.get_by_role('button',name='영상으로 보기',exact=True).click()
        f.locator('.movie[data-buffering="false"]').wait_for(timeout=30000)
        checks['unsupported_graphics_video_fallback']=True
        before=int(f.locator('.recording').get_attribute('data-step'))
        f.get_by_role('button',name='재생',exact=True).click();page.wait_for_timeout(400)
        f.get_by_role('button',name='일시정지',exact=True).click()
        checks['fallback_video_plays']=int(f.locator('.recording').get_attribute('data-step'))>before
        page.screenshot(path=str(ROOT/'artifacts/share-viewer/no-webgl-video-fallback.png'))
        browser.close()
    checks['no_page_errors']=not errors
    report={'checks':checks,'errors':errors,'source':'deployed viewer' if os.environ.get('CVR_TEST_PUBLIC') else 'latest build with public R2 data','limits':'Linux Chromium with/without WebGL; physical Windows hardware not directly controlled.'}
    name='extra-review-public.json' if os.environ.get('CVR_TEST_PUBLIC') else 'extra-review-audit.json'
    (ROOT/'artifacts/share-viewer'/name).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False),flush=True)
    assert all(checks.values()),report


if __name__=='__main__':run()
