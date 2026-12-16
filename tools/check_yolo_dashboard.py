"""Exercise the registered flight through the running local dashboard."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright


def main():
    parser=argparse.ArgumentParser();parser.add_argument('session',type=Path);args=parser.parse_args()
    root=args.session.resolve();data=json.loads((root/'dashboard.json').read_text());manifest=json.loads((root/'session.json').read_text())
    output=root/'qa';output.mkdir(exist_ok=True);errors=[];bad=[];checks={};videos=[]
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--enable-unsafe-swiftshader'])
        page=browser.new_page(viewport={'width':1600,'height':1100});page.set_default_timeout(60000)
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.on('response',lambda response:bad.append([response.status,response.url]) if response.status>=400 else None)
        page.goto(data['url'],wait_until='networkidle',timeout=120000)
        page.wait_for_function("document.querySelector('video')?.readyState>=2")
        page.wait_for_function("document.querySelector('.rerun-host')?.dataset.viewMode==='robot'")
        checks['default_step']=page.get_by_label('step 직접 입력',exact=True).input_value()==str(data['step'])
        picker=page.get_by_label('Gazebo 영상 선택',exact=True)
        options=picker.locator('option').evaluate_all('(es)=>es.map(e=>({id:e.value,label:e.textContent}))')
        checks['five_videos']=len(options)==5
        page.wait_for_timeout(1200);page.screenshot(path=str(output/'signals.png'),full_page=True)
        for index,option in enumerate(options):
            picker.select_option(option['id']);page.wait_for_function("document.querySelector('video')?.readyState>=2")
            page.wait_for_timeout(400)
            value=page.locator('video').evaluate('(v)=>({width:v.videoWidth,height:v.videoHeight,time:v.currentTime,error:v.error?.message||null})')
            assert value['width']>0 and not value['error'];videos.append(option|value)
            page.locator('.media-card').screenshot(path=str(output/f'video-{index}.png'))
        picker.select_option(options[0]['id'])
        page.get_by_label('step 직접 입력',exact=True).fill(str(data['step']))
        page.get_by_role('button',name='로봇 + 센서',exact=True).click()
        page.wait_for_function("document.querySelector('.rerun-host')?.dataset.viewMode==='combined'")
        checks['combined_scene']=True
        page.get_by_role('button',name='따라가기',exact=True).click()
        page.wait_for_timeout(1000);page.locator('.replay-grid').screenshot(path=str(output/'combined.png'))
        before=int(page.get_by_label('step 직접 입력',exact=True).input_value())
        page.get_by_role('button',name='기록 재생',exact=True).click();page.wait_for_timeout(1300)
        page.get_by_role('button',name='재생 정지',exact=True).click()
        checks['shared_playback_advances']=int(page.get_by_label('step 직접 입력',exact=True).input_value())>before
        stop=next(e for e in manifest['events'] if e['label']=='사람 감지 → 호버')
        page.get_by_label('이벤트로 이동',exact=True).select_option(str(stop['step']))
        checks['event_seek']=page.get_by_label('step 직접 입력',exact=True).input_value()==str(stop['step'])
        page.get_by_label('step 직접 입력',exact=True).fill(str(data['step']))
        page.get_by_role('tab',name='센서',exact=True).click();page.get_by_label('센서 종류',exact=True).wait_for()
        kinds=page.get_by_label('센서 종류',exact=True)
        checks['sensor_kinds']=set(kinds.locator('option').evaluate_all('(es)=>es.map(e=>e.value)'))=={'image','depth','pointcloud'}
        for kind in ['image','depth','pointcloud']:
            if kinds.input_value()!=kind:
                with page.expect_response(lambda response:'/recording.rrd?' in response.url and 'kind='+kind in response.url,timeout=120000) as response:
                    kinds.select_option(kind)
                assert response.value.status==200
            page.wait_for_function("!document.querySelector('.viewer-loading')",timeout=120000)
            page.wait_for_timeout(700)
            assert page.locator('.viewer-error').count()==0
            page.screenshot(path=str(output/f'sensor-{kind}.png'),full_page=True)
            checks['sensor_'+kind]=True
        page.get_by_role('button',name='다음 센서 프레임',exact=True).click()
        page.get_by_role('button',name='센서 기록 재생',exact=True).click();page.wait_for_timeout(800)
        page.get_by_role('button',name='센서 재생 정지',exact=True).click();checks['sensor_playback']=True
        checks['no_page_errors']=not errors;checks['no_failed_http']=not bad
        report={'passed':all(checks.values()),'checks':checks,'videos':videos,'page_errors':errors,'failed_http':bad,'url':data['url']}
        (output/'browser-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(json.dumps(report,ensure_ascii=False,indent=2));browser.close()
        assert report['passed']


if __name__=='__main__':main()
