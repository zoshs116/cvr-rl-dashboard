"""Cold/slow browser and Iframely ancestry fixtures. No Notion workspace edited."""
import asyncio
import json
import time
from pathlib import Path
from share_audit_config import share_id
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/share-viewer'
PUBLIC = 'https://cvr-rl-share-viewer.vercel.app'
SHARE = share_id('record')
LOCAL = f'http://127.0.0.1:8765/share-viewer/index.html?share={SHARE}&local=1'


async def run():
    OUT.mkdir(parents=True, exist_ok=True)
    checks, metrics, errors = {}, {}, []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=['--no-sandbox', '--enable-unsafe-swiftshader'])
        page = await browser.new_page(viewport={'width': 1440, 'height': 960})
        page.on('pageerror', lambda e: errors.append(str(e)))
        release, requested = asyncio.Event(), asyncio.Event()

        async def delay_video(route):
            requested.set()
            await release.wait()
            await route.continue_()

        await page.route('**/*.mp4', delay_video)
        await page.goto(LOCAL)
        await page.get_by_role('button', name='영상 보기', exact=True).click()
        frame = page.frame_locator('.player-frame')
        await frame.locator('.recording').wait_for()
        await asyncio.wait_for(requested.wait(), 20)
        before = await frame.locator('.recording').get_attribute('data-step')
        await frame.get_by_role('button', name='재생', exact=True).click()
        await page.wait_for_timeout(900)
        checks['buffering_holds_signal_time'] = before == await frame.locator('.recording').get_attribute('data-step')
        checks['blocked_video_not_ready'] = await frame.locator('video').evaluate('v=>v.readyState===0')
        release.set()
        await frame.locator('.movie[data-buffering="false"]').wait_for(timeout=30000)
        await page.wait_for_timeout(900)
        await frame.get_by_role('button', name='일시정지', exact=True).click()
        step = int(await frame.locator('.recording').get_attribute('data-step'))
        seconds = await frame.locator('video').evaluate('v=>v.currentTime')
        checks['decoded_video_drives_signals'] = step > int(before) and abs(seconds-step/50) < .05
        await frame.get_by_label('재생 시점').evaluate("el=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,800);el.dispatchEvent(new Event('input',{bubbles:true}));}")
        await frame.locator('.recording[data-step="800"]').wait_for()
        await page.wait_for_timeout(250)
        checks['paused_seek_matches_video_frame'] = abs(await frame.locator('video').evaluate('v=>v.currentTime')-16) < .03
        await frame.get_by_label('공유 장면 선택').select_option('1')
        await frame.locator('.recording[data-step="0"]').wait_for()
        await frame.get_by_label('공유 장면 선택').select_option('0')
        await frame.locator('.recording[data-step="800"]').wait_for()
        checks['returning_scene_restores_its_time'] = True
        print('Video buffering, frame sync, seek and scene restore passed', flush=True)
        await page.screenshot(path=str(OUT/'hardening-video.png'))
        await page.close()

        # Denied third-party browser storage must not break opening an embed,
        # or let sibling viewers consume GPU resources together.
        page = await browser.new_page(viewport={'width': 1440, 'height': 1000})
        page.on('pageerror', lambda e: errors.append(str(e)))
        await page.add_init_script("Object.defineProperty(window,'BroadcastChannel',{value:class{constructor(){throw new DOMException('Denied','SecurityError')}}});Storage.prototype.setItem=function(){throw new DOMException('Denied','SecurityError')};")
        # Serve the built viewer at its real HTTPS origin. An HTTPS parent
        # cannot embed a loopback HTTP fixture under normal browser policy.
        async def latest_viewer(route):
            from urllib.parse import urlsplit
            path = urlsplit(route.request.url).path.removeprefix('/share-viewer')
            file = ROOT/'share-viewer/dist'/path.lstrip('/')
            if path.startswith('/s/'):
                file = ROOT/'share-viewer/dist/index.html'
            if file.is_file():
                await route.fulfill(path=str(file))
            else:
                await route.abort()
        await page.route(PUBLIC+'/**', latest_viewer)
        secure = f'{PUBLIC}/s/{SHARE}'
        parent = 'https://www.notion.so/cvr-no-storage-fixture'
        wrapper = 'https://cdn.iframe.ly/cvr-no-storage-fixture'
        await page.route(parent, lambda r: r.fulfill(content_type='text/html', body=f'<!doctype html><iframe src="{wrapper}" style="border:0;width:1400px;height:950px"></iframe>'))
        await page.route(wrapper, lambda r: r.fulfill(content_type='text/html', body=f'<!doctype html><div style="display:flex"><iframe id="left" src="{secure}" style="width:680px;height:880px;border:0"></iframe><iframe id="right" src="{secure}" style="width:680px;height:880px;border:0"></iframe></div>'))
        await page.goto(parent)
        middle = page.frame_locator('iframe')
        left, right = middle.frame_locator('#left'), middle.frame_locator('#right')
        await left.get_by_role('button', name='영상 보기', exact=True).click()
        await left.frame_locator('.player-frame').locator('video').wait_for(timeout=30000)
        await right.get_by_role('button', name='영상 보기', exact=True).click()
        await right.frame_locator('.player-frame').locator('video').wait_for(timeout=30000)
        await left.locator('.player-frame').wait_for(state='detached', timeout=10000)
        checks['storage_denied_siblings_one_active'] = True
        print('Nested embeds work with BroadcastChannel and localStorage denied', flush=True)
        await page.close()

        # Cold cache and a modest laptop/network simulation, not a hardware guarantee.
        context = await browser.new_context(viewport={'width': 708, 'height': 800})
        page = await context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        client = await context.new_cdp_session(page)
        await client.send('Network.enable')
        await client.send('Network.setCacheDisabled', {'cacheDisabled': True})
        await client.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 100, 'downloadThroughput': 10_000_000/8, 'uploadThroughput': 1_000_000/8})
        await client.send('Emulation.setCPUThrottlingRate', {'rate': 4})
        requests = []
        page.on('request', lambda r: requests.append(r.url))
        start = time.monotonic()
        await page.goto(LOCAL)
        await page.get_by_role('button', name='영상 보기', exact=True).wait_for()
        metrics['cold_poster_seconds_10mbps_cpu4x'] = round(time.monotonic()-start, 2)
        checks['cold_poster_no_wasm_or_rrd'] = not any('.wasm' in u or '.rrd' in u for u in requests)
        start = time.monotonic()
        await page.get_by_role('button', name='영상 보기', exact=True).click()
        frame = page.frame_locator('.player-frame')
        await frame.locator('.movie[data-buffering="false"]').wait_for(timeout=60000)
        metrics['cold_video_ready_seconds_10mbps_cpu4x'] = round(time.monotonic()-start, 2)
        await frame.get_by_role('button', name='재생', exact=True).click()
        await page.wait_for_timeout(1500)
        await frame.get_by_role('button', name='일시정지', exact=True).click()
        metrics['video_quality_10mbps_cpu4x'] = await frame.locator('video').evaluate('v=>{const q=v.getVideoPlaybackQuality();return {total:q.totalVideoFrames,dropped:q.droppedVideoFrames,seconds:v.currentTime}}')
        checks['video_mode_never_loads_3d_engine'] = not any('.wasm' in u or '.rrd' in u for u in requests)
        checks['only_selected_signal_arrays_retained'] = int(await frame.locator('.recording').get_attribute('data-loaded-fields')) <= 6
        print('Cold-cache network and CPU simulation passed: '+json.dumps(metrics), flush=True)
        await context.close()
        await browser.close()

        # Real public headers, intercepted parent/wrapper documents only.
        for name in ['chromium', 'firefox']:
            browser = await getattr(p, name).launch(headless=True, **({'args':['--no-sandbox']} if name=='chromium' else {}))
            page = await browser.new_page(viewport={'width':1000,'height':900})
            page.on('pageerror', lambda e: errors.append(str(e)))
            for host in ['cdn.iframe.ly', 'iframely.net']:
                parent = 'https://app.notion.com/p/cvr-final-iframe-fixture'
                wrapper = f'https://{host}/cvr-final-iframe-fixture'
                await page.route(parent, lambda r: r.fulfill(content_type='text/html', body=f'<!doctype html><iframe src="{wrapper}" style="width:900px;height:800px;border:0"></iframe>'))
                await page.route(wrapper, lambda r: r.fulfill(content_type='text/html', body=f'<!doctype html><iframe src="{PUBLIC}/s/{SHARE}" style="width:850px;height:760px;border:0"></iframe>'))
                await page.goto(parent)
                await page.frame_locator('iframe').frame_locator('iframe').get_by_role('button', name='3D 보기', exact=True).wait_for(timeout=45000)
                checks[f'{name}_{host}_public_csp'] = True
                print(f'{name}: {host} public frame ancestry passed', flush=True)
                await page.unroute(parent)
                await page.unroute(wrapper)
            await page.screenshot(path=str(OUT/f'{name}-iframely-final.png'))
            await browser.close()

    checks['no_page_errors'] = not errors
    report = {'checks':checks,'metrics':metrics,'errors':errors,'limits':'Synthetic Notion/Iframely ancestry, Chromium CPU/network throttling, Linux Firefox. Not an actual Windows laptop or edited Notion page.'}
    (OUT/'hardening-audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    assert all(checks.values()), report


if __name__ == '__main__':
    asyncio.run(run())
