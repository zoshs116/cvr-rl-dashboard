"""One new15cm page: exact run, decoded playback, ending and old-data preservation."""
import json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.core import Store
ART=ROOT/'artifacts/support-rescue-15cm-success-20261102'


def main():
    reg=json.loads((ART/'REGISTERED.json').read_text());store=Store();run=store.run(reg['run_id'])
    assert len(run['media'])==1 and len(run['episodes'])==1
    media=run['media'][0];report={'errors':[],'api_errors':[],'page':reg['page_id']}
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
            expect(select.locator('option')).to_have_count(1);expect(select).to_have_value('0|8')
            if not page.locator('video').count():page.get_by_role('button',name='3D · 영상',exact=True).click()
            page.wait_for_function('(id)=>{const v=document.querySelector("video");return v?.readyState>=2 && v.currentSrc.includes(id)}',arg=media['id'])
            video=page.locator('video');meta=video.evaluate('(v)=>({duration:v.duration,width:v.videoWidth,height:v.videoHeight,src:v.currentSrc})')
            assert meta['width']==1280 and meta['height']==800 and abs(meta['duration']-31.24)<.03,meta
            video.evaluate('(v)=>{v.muted=true;return v.play()}');page.wait_for_timeout(700)
            assert video.evaluate('(v)=>v.currentTime')>.2
            video.evaluate('(v)=>{v.pause();v.currentTime=2.7}');page.wait_for_timeout(350)
            page.screenshot(path=str(ART/'landing.png'))
            video.evaluate('(v)=>{v.pause();v.currentTime=v.duration-.08}');page.wait_for_timeout(500)
            ending=video.evaluate('(v)=>({time:v.currentTime,ended:v.ended,ready:v.readyState,error:v.error?.message||null})')
            assert ending['time']>meta['duration']-.2 and ending['error'] is None
            page.screenshot(path=str(ART/'ending.png'))
            assert not report['errors'] and not report['api_errors'],report
            before=json.loads((ART/'CATALOG_BEFORE.json').read_text())
            with store.connect() as c:
                for table in ['policies','runs','evaluations','figures','files']:
                    now={r['id']:dict(r) for r in c.execute('SELECT * FROM "'+table+'"')}
                    for old in before.get(table,[]):assert now[old['id']]==old,(table,old['id'])
                tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0])
                oldnodes=json.loads(before['workspace_tree'][0]['document'])['nodes'];nodes={n['id']:n for n in tree['nodes']}
                for old in oldnodes:assert nodes[old['id']]==old
                assert len(nodes)==len(oldnodes)+1
            report.update(status='passed',metadata=meta,ending=ending,decoded=media['validation'],
                original_rows_and_pages_preserved=True,one_added_page_one_video=True,
                source_physical_start=9.4,source_physical_end=25.,encoded_half_speed=True)
        finally:
            (ART/'BROWSER.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));browser.close()
    print(json.dumps(report,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
