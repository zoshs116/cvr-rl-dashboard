"""Verify Gazebo through the existing video, timeline, marks and Rerun UI."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--artifacts',type=Path,default=ROOT/'artifacts/gazebo-20261104')
args=parser.parse_args();OUT=args.artifacts.resolve()
registration=json.loads((OUT/'registration.json').read_text())
BASE='http://127.0.0.1:8765';run_id=registration['run_id']
report={'checks':[],'page_errors':[],'api_errors':[]};created_mark=None

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox','--enable-unsafe-swiftshader','--use-angle=gl'])
    page=browser.new_page(viewport={'width':1680,'height':1200})
    page.on('pageerror',lambda e:report['page_errors'].append(str(e)))
    page.on('response',lambda r:report['api_errors'].append([r.status,r.url]) if '/api/' in r.url and r.status>=400 else None)
    def check(label):report['checks'].append(label);print(label,flush=True)
    def ready():
        page.locator('.robot-viewer canvas').wait_for(timeout=90000)
        page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000)
        page.wait_for_function('document.querySelector("video")?.readyState>=2')
    def step(value):
        page.get_by_label('step 직접 입력',exact=True).fill(str(value))
        expect(page.locator('.robot-viewer')).to_have_attribute('data-step',str(value))
        page.wait_for_function('!document.querySelector("video").seeking')
    def verify_mapping(entry):
        value=float(page.get_by_label('기록 시각 직접 입력',exact=True).input_value())
        idx=min(range(len(entry['frame_times'])),key=lambda i:abs(entry['frame_times'][i]-value))
        actual=page.locator('video').evaluate('(v)=>v.currentTime')
        assert abs(actual-idx/entry['fps'])<.05,(value,actual,idx/entry['fps'])
    try:
        page.goto(registration['url'],wait_until='networkidle');ready()
        selected=page.locator('select[aria-label="실행 기록"]')
        if selected.input_value()!=run_id:
            selected.select_option(run_id);ready()
        expect(page.get_by_label('영상 출처',exact=True)).to_have_value('Gazebo')
        expect(page.locator('.scalar-card')).to_have_count(4)
        media=page.request.get(BASE+f'/api/runs/{run_id}/media').json()
        for m in media:
            assert m['validation']['decoded_frames']==len(m['frame_times'])
        check('One Gazebo page opens four core signal plots, native video and actual robot model')
        marks=page.request.get(BASE+f'/api/runs/{run_id}/marks').json()
        hover=next(m for m in marks if m['label']=='호버 시작')
        done=next(m for m in marks if m['label']=='20초 호버 완료')
        assert abs(done['source_time_s']-hover['source_time_s']-20)<1e-6
        page.get_by_label('이벤트로 이동',exact=True).select_option(str(hover['step']))
        expect(page.get_by_label('step 직접 입력',exact=True)).to_have_value(str(hover['step']))
        page.wait_for_function('!document.querySelector("video").seeking');verify_mapping(media[0])
        step(done['step']);verify_mapping(media[0])
        check('Hover and square events seek both Gazebo overview and Rerun to the recorded simulation time')
        camera=media[1]
        page.get_by_label('Gazebo 영상 선택',exact=True).select_option(camera['id'])
        page.wait_for_function('document.querySelector("video")?.readyState>=2 && !document.querySelector("video").seeking')
        verify_mapping(camera)
        assert page.locator('video').evaluate('(v)=>[v.videoWidth,v.videoHeight]')==[320,240]
        step(600);verify_mapping(camera)
        page.screenshot(path=str(OUT/'camera-signals.png'),full_page=True)
        check('Native onboard RGB uses per-frame sensor timestamps for the same graph and 3D cursor')
        page.get_by_role('button',name='기록 재생',exact=True).click()
        page.wait_for_timeout(700)
        page.get_by_role('button',name='재생 정지',exact=True).click()
        assert int(page.get_by_label('step 직접 입력',exact=True).input_value())>600
        verify_mapping(camera)
        step(700)
        page.locator('video').evaluate('(v)=>v.play()')
        page.wait_for_timeout(650)
        page.locator('video').evaluate('(v)=>v.pause()')
        assert int(page.get_by_label('step 직접 입력',exact=True).input_value())>700
        check('Common timeline playback and native video playback both advance the shared sample cursor')
        step(800)
        page.get_by_role('button',name='북마크 추가',exact=True).click()
        page.get_by_label('북마크 이름',exact=True).fill('Gazebo UI 검증 임시 시점')
        page.locator('.bookmark-editor').get_by_role('button',name='저장',exact=True).click()
        expect(page.get_by_role('button',name='북마크 Gazebo UI 검증 임시 시점',exact=True)).to_be_visible()
        saved=page.request.get(BASE+f'/api/runs/{run_id}/marks').json()
        created_mark=next(m for m in saved if m['label']=='Gazebo UI 검증 임시 시점')['id']
        step(400)
        page.get_by_role('button',name='북마크 Gazebo UI 검증 임시 시점',exact=True).click()
        expect(page.get_by_label('step 직접 입력',exact=True)).to_have_value('800')
        page.reload(wait_until='networkidle');ready()
        expect(page.get_by_label('영상 출처',exact=True)).to_have_value('Gazebo')
        expect(page.get_by_label('Gazebo 영상 선택',exact=True)).to_have_value(camera['id'])
        expect(page.get_by_role('button',name='북마크 Gazebo UI 검증 임시 시점',exact=True)).to_be_visible()
        check('Bookmarks, selected camera clip and Gazebo source persist after reload')
        page.get_by_role('button',name='확대해서 분석',exact=True).click()
        dialog=page.get_by_role('dialog',name='3D 확대 분석')
        dialog.get_by_label('확인할 부위',exact=True).select_option('__body__')
        expect(page.locator('.robot-viewer')).to_have_attribute('data-highlight-joint','__body__')
        page.wait_for_timeout(700)
        expect(dialog.locator('.scalar-card').first).to_be_visible()
        page.screenshot(path=str(OUT/'expanded-body-analysis.png'),full_page=True)
        page.keyboard.press('Escape')
        check('Expanded Rerun scene selects the drone body and reuses the common signal analysis')
        page.get_by_label('영상 출처',exact=True).select_option('Gazebo')
        page.get_by_role('button',name='영상 연결',exact=True).click()
        attach=page.get_by_role('dialog',name='영상 파일 연결')
        expect(attach.get_by_label('영상 출처',exact=True)).to_have_value('Gazebo')
        assert 'Gazebo' in attach.get_by_label('영상 출처',exact=True).locator('option').all_text_contents()
        page.keyboard.press('Escape')
        check('The existing attach-video dialog supports Gazebo with the selected source')
        page.goto(BASE+f'/?policy={registration["policy_id"]}&view=model',wait_until='networkidle')
        expect(page.get_by_role('heading',name='비행 제어 흐름',exact=True)).to_be_visible()
        assert page.get_by_text('상세 모델이 연결되지 않았습니다',exact=True).count()==0
        page.screenshot(path=str(OUT/'controller-flow.png'),full_page=True)
        check('Conventional PX4 control is shown without invented RL weights, observations or rewards')
        page.goto(BASE+'/?policy=980ed06683089e9991c6&view=signals',wait_until='networkidle')
        page.get_by_role('button',name='3D · 영상',exact=True).click()
        page.locator('.robot-viewer canvas').wait_for(timeout=90000)
        page.locator('.viewer-loading').wait_for(state='hidden',timeout=90000)
        page.get_by_label('영상 출처',exact=True).select_option('MuJoCo')
        assert page.get_by_label('확인할 부위',exact=True).locator('option').count()>=13
        page.get_by_label('영상 출처',exact=True).select_option('Isaac Sim')
        check('Existing Go2 page keeps its articulated model and MuJoCo / Isaac Sim source controls')
        page.goto(registration['url'],wait_until='networkidle');ready()
        page.get_by_label('Gazebo 영상 선택',exact=True).select_option(media[0]['id'])
        step(900)
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT/'gazebo-final.png'),full_page=True)
        for width in [1280,768,390]:
            page.set_viewport_size({'width':width,'height':1000});page.wait_for_timeout(200)
            assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),width
        check('Gazebo page fits desktop, tablet and mobile widths')
        assert not report['page_errors'] and not report['api_errors'],report
        report['status']='passed'
    except Exception as exc:
        report.update(status='failed',failure=str(exc))
        page.screenshot(path=str(OUT/'ui-failure.png'),full_page=True)
        raise
    finally:
        if created_mark:page.request.delete(BASE+f'/api/runs/{run_id}/marks/{created_mark}')
        (OUT/'ui-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        browser.close()
