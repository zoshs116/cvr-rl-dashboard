"""Browser check: five named choices, five actual Rerun scenes and videos."""
import io
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright,expect

APP=Path(__file__).resolve().parents[1];sys.path.insert(0,str(APP))
from backend.core import Store,digest

ART=APP/'artifacts/native-height-showcase-20261105/rerun_upgrade'


def main():
    reg=json.loads((ART/'REGISTERED.json').read_text());store=Store()
    report=dict(checks=[],heights=[],errors=[],api_errors=[])
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox','--use-angle=gl'])
        page=browser.new_page(viewport={'width':1680,'height':1100})
        page.on('pageerror',lambda e:report['errors'].append(str(e)))
        page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
        try:
            page.goto(reg['url'],wait_until='networkidle')
            select=page.get_by_role('combobox',name='실행 기록',exact=True)
            expect(select.locator('option')).to_have_count(6) # placeholder + five heights
            labels=select.locator('option').all_text_contents()
            assert all(any(f'{cm:02d}cm' in label for label in labels) for cm in [7,8,9,10,11]),labels
            report['checks'].append('One page with exactly five named height runs, not an aggregate episode menu')
            for r in reg['runs']:
                cm=r['height_cm'];select.select_option(r['run_id']);expect(select).to_have_value(r['run_id'])
                run=store.run(r['run_id']);media=run['media'][0]
                if not page.locator('video').count():page.get_by_role('button',name='3D · 영상',exact=True).click()
                host=page.locator('.recorded-scene-viewer')
                expect(host).to_have_attribute('data-view-mode','robot',timeout=90000)
                page.wait_for_function('()=>!!document.querySelector(".recorded-scene-viewer")?.dataset.recordingId',{ 'timeout':90000 })
                canvas=host.locator('canvas');canvas.wait_for(timeout=90000)
                page.wait_for_function('(id)=>{const v=document.querySelector("video");return v?.readyState>=2&&v.currentSrc.includes(id)}',arg=media['id'])
                expect(page.get_by_text('로봇 모델이 연결되지 않았습니다',exact=True)).to_have_count(0)
                video=page.locator('video');video.evaluate('(v)=>{v.muted=true;return v.play()}')
                page.wait_for_timeout(750)
                assert video.evaluate('(v)=>v.currentTime')>.2
                moving_step=int(host.get_attribute('data-step'))
                assert moving_step>run['metadata']['default_step']
                video.evaluate('(v)=>{v.pause();v.currentTime=v.duration-.08}')
                page.wait_for_timeout(700)
                displayed=int(host.get_attribute('data-step'));physical=float(store.table(run['id'],'0','0')['_time'].to_pylist()[-1])
                assert displayed>=run['metadata']['paired_playback']['end_step']-3
                picture=np.asarray(Image.open(io.BytesIO(canvas.screenshot())).convert('RGB')).astype(int)
                dark=((picture.max(2)-picture.min(2))<65)&(picture.min(2)<160)
                assert int(dark.sum())>600,(cm,int(dark.sum()))
                assert host.locator('.viewer-error').count()==0
                assert digest(Path(media['file']['path']))==r['video_sha']
                page.screenshot(path=str(ART/f'browser_{cm:02d}cm.png'))
                report['heights'].append(dict(height_cm=cm,run_id=r['run_id'],recording_id=host.get_attribute('data-recording-id'),
                    rendered_dark_pixels=int(dark.sum()),playing_step=moving_step,end_cursor_step=displayed,
                    physical_end_s=physical,correct_lower_plane_z=run['robot']['scene_boxes'][1]['center'][2]+.005,
                    video=media['validation'],screenshot=str(ART/f'browser_{cm:02d}cm.png')))
                print('BROWSER_HEIGHT_OK',cm,flush=True)
            # Selection highlighting is real Rerun material patching, not an image.
            joint=page.get_by_role('combobox',name='확인할 부위',exact=True)
            joint.select_option('FR_calf_joint')
            expect(host).to_have_attribute('data-highlight-joint','FR_calf_joint',timeout=60000)
            page.screenshot(path=str(ART/'browser_joint_selected.png'))
            report['checks'].append('Recorded base quaternion and12joints render; real joint selection highlights the selected link')
            page.get_by_role('button',name='확대해서 분석',exact=True).click()
            dialog=page.get_by_role('dialog',name='3D 확대 분석')
            expect(dialog).to_be_visible()
            expect(dialog.locator('.recorded-scene-viewer')).to_have_attribute('data-highlight-joint','FR_calf_joint')
            page.screenshot(path=str(ART/'browser_expanded.png'))
            page.keyboard.press('Escape')
            # Clear this gallery's test selection and return its menu to7cm.
            page.get_by_role('combobox',name='확인할 부위',exact=True).select_option('')
            select.select_option(reg['runs'][0]['run_id'])
            expect(select).to_have_value(reg['runs'][0]['run_id'])
            page.goto(reg['figure_url'],wait_until='networkidle')
            expect(page.get_by_role('heading',name='정리 그래프',exact=True)).to_be_visible()
            for fid in reg['figures']:
                response=page.request.get(f'http://127.0.0.1:8765/api/policies/{reg["policy_id"]}/figures/{fid}/png')
                assert response.status==200 and len(response.body())>10000
            page.screenshot(path=str(ART/'browser_figures.png'),full_page=True)
            report['checks'].append('Both original success-rate figures still open on the same page')
            assert not report['errors'] and not report['api_errors'],report
            before=json.loads((ART/'CATALOG_BEFORE.json').read_text())
            with store.connect() as c:
                for table in ['policies','runs','evaluations','figures','files']:
                    now={r['id']:dict(r) for r in c.execute('SELECT * FROM '+table)}
                    for old in before.get(table,[]):
                        if table=='policies' and old['id']==reg['policy_id']:continue
                        if table=='runs' and old['id']=='12ef1a7ae2659358818c':continue
                        assert now[old['id']]==old,(table,old['id'])
                previous=json.loads(before['workspace_tree'][0]['document'])['nodes']
                current=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0])['nodes']
                assert len(previous)==len(current)
                byid={n['id']:n for n in current}
                for old in previous:
                    if old['id']!=reg['page_id']:assert byid[old['id']]==old
            report.update(status='passed',one_page=True,runs=5,videos=5,rrds=5,unrelated_records_unchanged=True,
                sensor_claim='No pointcloud/height-input sensor data was invented; these original captures did not contain it.')
        except Exception as exc:
            report.update(status='failed',failure=str(exc));page.screenshot(path=str(ART/'browser_failure.png'));raise
        finally:
            (ART/'BROWSER.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));browser.close()
    print(json.dumps(report,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
