"""Real browser checks against independent static hosting (no dashboard API)."""
import json
from pathlib import Path
from share_audit_config import share_id
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/share-viewer'
OUT.mkdir(parents=True, exist_ok=True)
SHARE = share_id('record')
URL = f'http://127.0.0.1:18765/share-viewer/index.html?share={SHARE}&local=1'


def run():
    checks = {}
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--enable-unsafe-swiftshader'])
        page = browser.new_page(viewport={'width': 1440, 'height': 1040}, device_scale_factor=1)
        requests = []
        page.on('request', lambda r: requests.append(r.url))
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(URL)
        page.get_by_role('button', name='3D 보기', exact=True).wait_for()
        page.wait_for_timeout(400)
        checks['poster_loads_no_wasm_or_recording'] = not any('.wasm' in u or '.rrd' in u for u in requests)
        page.screenshot(path=str(OUT/'poster.png'))
        page.get_by_role('button', name='3D 보기', exact=True).click()
        frame = page.frame_locator('.player-frame')
        frame.locator('.scene-host[data-ready="true"]').wait_for(timeout=90000)
        checks['standalone_3d_rendered'] = True
        frame.locator('.graph-canvas').first.wait_for()
        page.screenshot(path=str(OUT/'3d-signals.png'))
        print('3d ready', flush=True)
        options = frame.get_by_label('관절·몸통 선택').locator('option').evaluate_all('(nodes)=>nodes.map(n=>({value:n.value,label:n.textContent}))')
        joint = next(o for o in options if o['value'] and o['value'] != '__body__')
        frame.get_by_label('관절·몸통 선택').select_option(joint['value'])
        frame.locator(f'.scene-host[data-joint="{joint["value"]}"]').wait_for()
        checks['joint_highlight_patch'] = True
        modes = frame.get_by_label('3D 보기').locator('option').evaluate_all('(nodes)=>nodes.map(n=>n.value)')
        if 'points' in modes:
            frame.get_by_label('3D 보기').select_option('points')
            frame.locator('.scene-host[data-view^="points:"]').wait_for()
            page.wait_for_timeout(300)
            page.screenshot(path=str(OUT/'sensor-points.png'))
            checks['static_sensor_view_patch'] = True
            frame.get_by_label('3D 보기').select_option('robot')
        slider = frame.get_by_label('재생 시점')
        slider.evaluate("el=>{const set=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;set.call(el,'800');el.dispatchEvent(new Event('input',{bubbles:true}));}")
        frame.locator('.recording[data-step="800"]').wait_for()
        page.wait_for_timeout(300)
        checks['rerun_cursor_synced'] = abs(float(frame.locator('.rerun-canvas').get_attribute('data-viewer-step'))-800) < 1
        frame.get_by_role('button', name='영상', exact=True).click()
        video = frame.locator('video')
        video.wait_for()
        page.wait_for_timeout(800)
        actual = video.evaluate('v=>({time:v.currentTime,duration:v.duration,ready:v.readyState})')
        checks['video_cursor_synced'] = abs(actual['time']-16) < .05
        frame.get_by_role('button', name='재생', exact=True).click()
        page.wait_for_timeout(700)
        frame.get_by_role('button', name='일시정지', exact=True).click()
        step = int(frame.locator('.recording').get_attribute('data-step'))
        actual_time = video.evaluate('v=>v.currentTime')
        checks['video_play_pause_sync'] = step > 800 and abs(actual_time-step/50) < .08
        page.screenshot(path=str(OUT/'video-signals.png'))
        frame.get_by_label('공유 장면 선택').select_option('1')
        frame.locator('.recording[data-step="0"]').wait_for()
        checks['scene_switching'] = True
        page.get_by_role('button', name='장면 닫기 · 자원 해제').click()
        page.locator('.player-frame').wait_for(state='detached')
        checks['close_destroys_inner_iframe'] = True
        page.get_by_role('button', name='영상 보기', exact=True).click()
        frame = page.frame_locator('.player-frame')
        frame.locator('.recording[data-step="0"]').wait_for()
        checks['restores_last_scene'] = frame.get_by_label('공유 장면 선택').input_value() == '1'
        print('timeline and resource release passed', flush=True)
        page.goto('http://127.0.0.1:18765/multi.html')
        left = page.frame_locator('#left')
        right = page.frame_locator('#right')
        left.get_by_role('button', name='3D 보기', exact=True).click()
        left.frame_locator('.player-frame').locator('.scene-host[data-ready="true"]').wait_for(timeout=90000)
        right.get_by_role('button', name='영상 보기', exact=True).click()
        right.frame_locator('.player-frame').locator('video').wait_for(timeout=30000)
        left.locator('.player-frame').wait_for(state='detached')
        checks['separate_embed_iframes_one_active'] = True
        page.screenshot(path=str(OUT/'multi-iframe.png'))
        page.evaluate("const gap=document.createElement('div');gap.style.cssText='height:2500px;width:1px;flex:none';document.body.append(gap);window.scrollTo(0,1400);")
        right.locator('.player-frame').wait_for(state='detached', timeout=10000)
        checks['offscreen_destroys_inner_iframe'] = True
        checks['no_dashboard_api_calls'] = not any('/api/' in u for u in requests)
        checks['no_page_errors'] = not errors
        result = {'checks': checks, 'errors': errors, 'video': actual, 'request_count': len(requests)}
        (OUT/'audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
        print(json.dumps(result, ensure_ascii=False), flush=True)
        browser.close()
        assert all(checks.values()), result


if __name__ == '__main__':
    run()
