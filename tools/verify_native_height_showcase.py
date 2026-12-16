"""Verify the one new gallery, all five videos, plots, and old-row protection."""
import json
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright,expect

APP=Path(__file__).resolve().parents[1];sys.path.insert(0,str(APP))
from backend.core import Store
from register_native_height_showcase import ART,preserved


def main():
    reg=json.loads((ART/'REGISTERED.json').read_text());store=Store();run=store.run(reg['run_id'])
    report=dict(page=reg['page_id'],videos=[],figures=[],errors=[],api_errors=[])
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl'])
        page=browser.new_page(viewport={'width':1600,'height':1050})
        page.on('pageerror',lambda e:report['errors'].append(str(e)))
        page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
        try:
            page.goto(reg['url'],wait_until='networkidle')
            expect(page.get_by_role('combobox',name='현재 정책',exact=True)).to_have_value(reg['policy_id'])
            expect(page.get_by_role('combobox',name='실행 기록',exact=True)).to_have_value(reg['run_id'])
            select=page.get_by_role('combobox',name='환경 · 에피소드',exact=True)
            expect(select.locator('option')).to_have_count(5)
            for cm in [7,8,9,10,11]:
                select.select_option('0|'+str(cm));expect(select).to_have_value('0|'+str(cm))
                if not page.locator('video').count():page.get_by_role('button',name='3D · 영상',exact=True).click()
                media=next(m for m in run['media'] if str(m['episode'])==str(cm))
                page.wait_for_function('(id)=>{const v=document.querySelector("video");return v?.readyState>=2 && v.currentSrc.includes(id)}',arg=media['id'])
                v=page.locator('video')
                meta=v.evaluate('(v)=>({duration:v.duration,width:v.videoWidth,height:v.videoHeight,src:v.currentSrc})')
                assert meta['width']==960 and meta['height']==640 and abs(meta['duration']-media['duration'])<.04
                v.evaluate('(v)=>{v.muted=true;return v.play()}');page.wait_for_timeout(650)
                assert v.evaluate('(v)=>v.currentTime')>.2
                v.evaluate('(v)=>{v.pause();v.currentTime=v.duration-.08}');page.wait_for_timeout(400)
                end=v.evaluate('(v)=>({time:v.currentTime,error:v.error?.message||null})')
                assert end['time']>meta['duration']-.2 and end['error'] is None
                report['videos'].append(dict(height_cm=cm,metadata=meta,ending=end,validation=media['validation']))
                if cm in [7,11]:page.screenshot(path=str(ART/f'browser_{cm}cm_end.png'))
            # Reset the one page to its first height without changing other pages.
            select.select_option('0|7')
            page.goto(reg['figure_url'],wait_until='networkidle')
            expect(page.get_by_role('heading',name='정리 그래프',exact=True)).to_be_visible()
            for fid in reg['figures']:
                response=page.request.get(f'http://127.0.0.1:8765/api/policies/{reg["policy_id"]}/figures/{fid}/png')
                assert response.status==200 and len(response.body())>10000
                report['figures'].append(dict(id=fid,status=response.status,bytes=len(response.body())))
            page.screenshot(path=str(ART/'browser_figures.png'),full_page=True)
            assert not report['errors'] and not report['api_errors'],report
            preserved(store,json.loads((ART/'CATALOG_BEFORE.json').read_text()))
            report.update(status='passed',old_rows_pages_unchanged=True,one_new_page=True)
        finally:
            (ART/'BROWSER.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));browser.close()
    print(json.dumps(report,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
