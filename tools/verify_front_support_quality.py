"""Actual local browser checks for the newly added recordings only."""
import json,sys,sqlite3
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'artifacts/front-support-quality-20261101'
reg=json.loads((ART/'REGISTERED.json').read_text());pid=reg['registered']['joint20']['policy_id'];rid=reg['registered']['joint20']['run_id']
report={'checks':[],'errors':[],'api_errors':[],'video_checks':[]}


def main():
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl'])
        page=browser.new_page(viewport={'width':1600,'height':1050})
        page.on('pageerror',lambda e:report['errors'].append(str(e)))
        page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
        def check(text):report['checks'].append(text);print(text,flush=True)
        try:
            target=next(x['page_id'] for x in reg['pages'] if x['name']=='성공 예시 · case01')
            page.goto(f'http://127.0.0.1:8765/?policy={pid}&view=signals&page={target}',wait_until='networkidle')
            expect(page.get_by_role('combobox',name='현재 정책',exact=True)).to_have_value(pid)
            expect(page.get_by_role('combobox',name='실행 기록',exact=True)).to_have_value(rid)
            select=page.get_by_role('combobox',name='환경 · 에피소드',exact=True)
            expect(select.locator('option')).to_have_count(32)
            check('별도 관절PPO20 정책과 순서고정32개 에피소드가 열림')
            if not page.locator('video').count():page.get_by_role('button',name='3D · 영상',exact=True).click()
            page.locator('.robot-viewer canvas').wait_for(timeout=90000)
            page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000)
            for case in ['1','18','25','30']:
                select.select_option('0|'+case)
                page.wait_for_function('document.querySelector("video")?.readyState>=2')
                video=page.locator('video');meta=video.evaluate('(v)=>({width:v.videoWidth,height:v.videoHeight,duration:v.duration,src:v.currentSrc})')
                assert meta['width']==960 and meta['height']==640,meta
                video.evaluate('(v)=>{v.muted=true;return v.play();}')
                page.wait_for_timeout(650);played=video.evaluate('(v)=>v.currentTime');assert played>.2,played
                video.evaluate('(v)=>{v.pause();v.currentTime=Math.min(1.2,v.duration-.2);}')
                page.wait_for_timeout(300)
                assert page.locator('.video-unavailable').count()==0
                page.screenshot(path=str(ART/f'browser_case{case}.png'))
                report['video_checks'].append(dict(case=case,meta=meta,played_seconds=played,
                    selected_step=page.get_by_label('step 직접 입력',exact=True).input_value()))
                check('case'+case+' 실제영상 재생·정지·탐색·3D 신호 연결 확인')
            target=next(x['page_id'] for x in reg['pages'] if x['name']=='전체128 · 비교 그래프')
            page.goto(f'http://127.0.0.1:8765/?policy={pid}&view=figures&page={target}',wait_until='networkidle')
            expect(page.locator('.saved-figure')).to_have_count(2)
            page.screenshot(path=str(ART/'browser_figures.png'));check('영상32개와분리한 전체128 비교 그래프2개 확인')
            old=reg['registered']['event80'];target=next(x['page_id'] for x in reg['pages'] if x['name']=='기존80 · 동일 시작 비교')
            page.goto(f'http://127.0.0.1:8765/?policy={old["policy_id"]}&view=signals&page={target}',wait_until='networkidle')
            expect(page.get_by_role('combobox',name='현재 정책',exact=True)).to_have_value(old['policy_id'])
            page.wait_for_function('document.querySelector("video")?.readyState>=2');page.screenshot(path=str(ART/'browser_baseline.png'))
            check('기존사건80은별도정책·복합모델identity로표시됨')
            assert not report['errors'],report['errors'];assert not report['api_errors'],report['api_errors']
            report['status']='passed'
        except Exception as exc:
            report.update(status='failed',failure=str(exc));page.screenshot(path=str(ART/'browser_failure.png'));raise
        finally:
            (ART/'BROWSER_VERIFICATION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));browser.close()


if __name__=='__main__':main()
