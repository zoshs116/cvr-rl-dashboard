"""Public Vercel/R2 integration and a local, intercepted Notion-origin parent.

The synthetic parent is only a browser test fixture, never a real Notion page.
No Notion workspace is read or modified.
"""
import json
import time
from pathlib import Path
from share_audit_config import share_id
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/share-viewer'
BASE = 'https://cvr-rl-share-viewer.vercel.app'
RECORD = BASE+'/s/'+share_id('record')
COURSE = BASE+'/s/'+share_id('course')


def run():
    checks, errors, timings = {}, [], {}
    OUT.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--enable-unsafe-swiftshader'])
        page = browser.new_page(viewport={'width': 1440, 'height': 1000})
        requests = []
        page.on('request', lambda r: requests.append(r.url))
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(RECORD)
        page.get_by_role('button', name='3D 보기', exact=True).wait_for()
        checks['public_poster_loads_no_rerun'] = not any('.rrd' in u or '.wasm' in u for u in requests)
        start = time.monotonic()
        page.get_by_role('button', name='3D 보기', exact=True).click()
        f = page.frame_locator('.player-frame')
        f.locator('.scene-host[data-ready="true"]').wait_for(timeout=90000)
        timings['first_record_3d_seconds'] = round(time.monotonic()-start, 2)
        checks['public_record_3d'] = True
        print('Public Rerun ready', flush=True)
        f.get_by_label('관절·몸통 선택').select_option('__body__')
        f.locator('.scene-host[data-joint="__body__"]').wait_for()
        checks['public_joint_material_patch'] = True
        f.get_by_label('3D 보기').select_option('points')
        f.locator('.scene-host[data-view^="points:"]').wait_for()
        checks['public_sensor_view_patch'] = True
        f.get_by_label('3D 보기').select_option('robot')
        f.get_by_label('재생 시점').evaluate("el=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,800);el.dispatchEvent(new Event('input',{bubbles:true}));}")
        f.locator('.recording[data-step="800"]').wait_for()
        page.wait_for_timeout(200)
        checks['public_3d_time_sync'] = abs(float(f.locator('.rerun-canvas').get_attribute('data-viewer-step'))-800)<1
        page.screenshot(path=str(OUT/'public-record-3d.png'))
        f.get_by_role('button', name='영상', exact=True).click()
        f.locator('video').wait_for()
        page.wait_for_timeout(800)
        checks['public_video_seek_range'] = abs(f.locator('video').evaluate('v=>v.currentTime')-16)<.05
        f.get_by_role('button', name='재생', exact=True).click()
        page.wait_for_timeout(900)
        f.get_by_role('button', name='일시정지', exact=True).click()
        step = int(f.locator('.recording').get_attribute('data-step'))
        checks['public_video_pause_sync'] = step>800 and abs(f.locator('video').evaluate('v=>v.currentTime')-step/50)<.1
        f.get_by_label('공유 장면 선택').select_option('1')
        f.locator('.recording[data-step="0"]').wait_for()
        checks['public_scene_switch'] = True
        page.screenshot(path=str(OUT/'public-record-video.png'))
        # Observe the common 708px Notion content width.
        page.set_viewport_size({'width':708,'height':760})
        page.screenshot(path=str(OUT/'public-compact.png'))
        page.set_viewport_size({'width':1440,'height':1000})
        synthetic = 'https://www.notion.so/cvr-rl-embed-test-fixture'
        html = f'<!doctype html><html lang="ko"><body style="margin:0;display:flex"><iframe id="left" title="기록" allow="fullscreen" style="width:50%;height:940px;border:0" src="{RECORD}"></iframe><iframe id="right" title="코스" allow="fullscreen" style="width:50%;height:940px;border:0" src="{COURSE}"></iframe></body></html>'
        page.route(synthetic, lambda route: route.fulfill(content_type='text/html', body=html))
        page.goto(synthetic)
        left, right = page.frame_locator('#left'), page.frame_locator('#right')
        left.get_by_role('button', name='3D 보기', exact=True).click()
        left.frame_locator('.player-frame').locator('.scene-host[data-ready="true"]').wait_for(timeout=90000)
        right.get_by_role('button', name='3D 보기', exact=True).click()
        right.frame_locator('.player-frame').locator('.scene-host[data-ready="true"]').wait_for(timeout=90000)
        left.locator('.player-frame').wait_for(state='detached')
        checks['notion_origin_csp_and_cors'] = True
        checks['different_share_iframes_one_active'] = True
        page.screenshot(path=str(OUT/'public-notion-origin-iframes.png'))
        page.evaluate("const gap=document.createElement('div');gap.style.cssText='height:2500px;width:1px;flex:none';document.body.append(gap);window.scrollTo(0,1400)")
        right.locator('.player-frame').wait_for(state='detached', timeout=10000)
        checks['notion_origin_offscreen_release'] = True
        checks['no_local_api_or_data_calls'] = not any('127.0.0.1' in u or '/api/runs/' in u or '/share-data/' in u for u in requests)
        checks['no_page_errors'] = not errors
        report = {'checks':checks,'errors':errors,'timings':timings,'fixture':'synthetic Notion-origin parent; no real Notion workspace edited','gpu':'headless Chromium software renderer; not a universal performance guarantee'}
        (OUT/'public-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(json.dumps(report,ensure_ascii=False),flush=True)
        browser.close()
        assert all(checks.values()),report


if __name__ == '__main__':
    run()
