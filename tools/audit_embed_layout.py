"""Real 3D controls inside a resizable iframe; no Notion workspace is edited."""
import json
from pathlib import Path
from share_audit_config import share_id
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/share-viewer'
RECORD = f'http://127.0.0.1:8765/share-viewer/index.html?share={share_id("record")}&local=1'


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    checks, sizes, errors, requests = {}, {}, [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox','--enable-unsafe-swiftshader'])
        page = browser.new_page(viewport={'width':1500,'height':1000})
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('request', lambda r:requests.append(r.url))
        parent = 'http://127.0.0.1:8765/embed-layout-fixture'
        page.route(parent, lambda r:r.fulfill(content_type='text/html', body=f'<!doctype html><body style="margin:0"><iframe id="embed" src="{RECORD}" style="width:708px;height:450px;border:0;display:block" allow="fullscreen"></iframe>'))
        page.goto(parent)
        outer = page.frame_locator('#embed')
        outer.get_by_role('button', name='3D 보기', exact=True).click()
        f = outer.frame_locator('.player-frame')
        f.locator('.scene-host[data-ready="true"]').wait_for(timeout=90000)
        for width,height in [(708,450),(708,620),(1000,700),(390,600),(320,400),(1440,900)]:
            page.locator('#embed').evaluate('(e,s)=>{e.style.width=s[0]+"px";e.style.height=s[1]+"px"}',[width,height])
            page.wait_for_timeout(200)
            geometry = f.get_by_role('button',name='재생',exact=True).evaluate('''e=>{
                const r=e.getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
                return {x:r.x,y:r.y,width:r.width,height:r.height,viewport:[innerWidth,innerHeight],
                    visible:r.top>=0&&r.left>=0&&r.bottom<=innerHeight&&r.right<=innerWidth,
                    hit:hit===e||e.contains(hit),pageOverflow:document.documentElement.scrollWidth>innerWidth+1};
            }''')
            sizes[f'{width}x{height}']=geometry
            checks[f'{width}x{height}_button_visible_and_clickable'] = geometry['visible'] and geometry['hit'] and geometry['viewport']==[width,height] and not geometry['pageOverflow']
            f.get_by_label('재생 시점').evaluate("e=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,0);e.dispatchEvent(new Event('input',{bubbles:true}));}")
            before = int(f.locator('.recording').get_attribute('data-step'))
            f.get_by_role('button',name='재생',exact=True).click()
            page.wait_for_timeout(350)
            f.get_by_role('button',name='일시정지',exact=True).evaluate('e=>e.click()')
            after = int(f.locator('.recording').get_attribute('data-step'))
            checks[f'{width}x{height}_3d_play_advances'] = after > before
            page.wait_for_timeout(100)
            checks[f'{width}x{height}_3d_signal_time_matches'] = abs(float(f.locator('.rerun-canvas').get_attribute('data-viewer-step'))-after) < 1
            if (width,height) in [(708,450),(390,600),(1440,900)]:
                page.screenshot(path=str(OUT/f'embed-{width}x{height}-fixed.png'))
            print(f'{width}x{height}: visible={geometry["visible"]}, hit={geometry["hit"]}, advanced={after-before}', flush=True)
        rrd=[u for u in requests if u.endswith('.rrd')]
        checks['resize_does_not_reload_recording'] = bool(rrd) and len(rrd)==len(set(rrd))
        f.get_by_role('button',name='영상',exact=True).click()
        f.locator('.movie[data-buffering="false"]').wait_for(timeout=30000)
        checks['video_preserves_aspect_ratio'] = f.locator('video').evaluate('e=>getComputedStyle(e).objectFit==="contain"')
        checks['video_mode_releases_3d_canvas'] = f.locator('.rerun-canvas').count()==0
        f.get_by_role('button',name='3D',exact=True).click()
        f.locator('.scene-host[data-ready="true"]').wait_for(timeout=90000)
        checks['video_to_3d_switch'] = True
        outer.get_by_role('button',name='장면 닫기 · 자원 해제').click()
        outer.locator('.player-frame').wait_for(state='detached')
        checks['close_releases_viewer'] = True
        browser.close()
    checks['no_page_errors'] = not errors
    result={'checks':checks,'sizes':sizes,'errors':errors,'limit':'Chromium on Linux, real exported Rerun recording in simulated embed dimensions; physical Windows hardware and Notion itself not directly controlled.'}
    (OUT/'embed-layout-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False),flush=True)
    assert all(checks.values()),result


if __name__=='__main__':
    run()
