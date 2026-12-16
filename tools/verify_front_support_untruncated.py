"""Browser check of the two retained pages and the new real ending."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
ART=ROOT/'artifacts/front-support-quality-20261101/untruncated-success'
REG=json.loads((ART/'RESULT.json').read_text())


def main():
    report={'errors':[],'api_errors':[],'videos':[]}
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl'])
        page=browser.new_page(viewport={'width':1600,'height':1050})
        page.on('pageerror',lambda e:report['errors'].append(str(e)))
        page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
        try:
            for kind,pageid,rid in [('success',REG['page_id'],REG['new_run_id']),('failure','774793757f8f4dca9532','cacd687a1bacf70008d0')]:
                page.goto(f'http://127.0.0.1:8765/?policy={REG["policy_id"]}&view=signals&page={pageid}',wait_until='networkidle')
                expect(page.get_by_role('combobox',name='실행 기록',exact=True)).to_have_value(rid)
                expect(page.get_by_role('combobox',name='환경 · 에피소드',exact=True).locator('option')).to_have_count(1)
                if not page.locator('video').count():page.get_by_role('button',name='3D · 영상',exact=True).click()
                page.wait_for_function('document.querySelector("video")?.readyState>=2')
                video=page.locator('video');meta=video.evaluate('(v)=>({duration:v.duration,width:v.videoWidth,height:v.videoHeight,src:v.currentSrc})')
                assert meta['width']==960 and meta['height']==640
                if kind=='success':assert meta['duration']>=13.5
                video.evaluate('(v)=>{v.muted=true;return v.play()}');page.wait_for_timeout(600)
                assert video.evaluate('(v)=>v.currentTime')>.2
                video.evaluate('(v)=>{v.pause();v.currentTime=v.duration-.12}')
                page.wait_for_timeout(600)
                ending=video.evaluate('(v)=>({time:v.currentTime,ended:v.ended,ready:v.readyState})')
                assert ending['time']>meta['duration']-.3,ending
                page.screenshot(path=str(ART/f'{kind}_real_ending.png'))
                report['videos'].append(dict(kind=kind,run=rid,meta=meta,ending=ending))
            assert not report['errors'] and not report['api_errors'],report
            report['status']='passed'
        finally:
            (ART/'BROWSER.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));browser.close()
    print(json.dumps(report,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
