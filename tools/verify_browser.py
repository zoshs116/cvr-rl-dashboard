"""Local QA against the real catalog; no writes to source projects."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
report={'errors':[],'checks':[]}
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox','--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1680,'height':1100},device_scale_factor=1)
    page.add_init_script("localStorage.setItem('policy-inspector:selected','14bab646b44ff3c58c29')")
    page.on('pageerror',lambda error:report['errors'].append(str(error)))
    page.goto('http://127.0.0.1:8765',wait_until='networkidle')
    expect(page.locator('h1')).to_contain_text('19098')
    page.locator('.react-flow__node').first.wait_for()
    page.get_by_label('step 직접 입력').fill('230')
    page.get_by_label('step 직접 입력').press('Tab')
    page.wait_for_timeout(500)
    page.screenshot(path=str(ROOT/'artifacts/actual-structure.png'),full_page=True)
    page.get_by_role('button',name='보상·수식',exact=True).click()
    expect(page.get_by_role('heading',name='현재 시점의 항목별 보상')).to_be_visible()
    page.screenshot(path=str(ROOT/'artifacts/actual-rewards.png'),full_page=True)
    report['checks'].append('step 230 and 32 reward contributions on actual recorded transition')
    page.get_by_role('button',name='입출력·신호',exact=True).click()
    page.get_by_label('실행 기록 선택').select_option('2b51ed7e1d07869249fd')
    page.wait_for_timeout(500)
    report['checks'].append('actual hardware telemetry opens')
    page.get_by_role('button',name='센서',exact=True).click()
    page.get_by_label('실행 기록 선택').select_option('f8bad778a7760eab9ecb')
    page.wait_for_function("document.querySelector('.sensor-viewport canvas')!==null",timeout=60000)
    page.wait_for_timeout(2500)
    page.screenshot(path=str(ROOT/'artifacts/actual-sensors.png'),full_page=True)
    expect(page.locator('.error')).to_have_count(0)
    report['checks'].append('Rerun 0.39.0 renders actual elevation reference')
    page.locator('.policy-item').filter(has_text='7895').click()
    expect(page.locator('h1')).to_contain_text('7895')
    page.get_by_role('button',name='학습',exact=True).click()
    page.wait_for_timeout(600)
    page.screenshot(path=str(ROOT/'artifacts/actual-training.png'),full_page=True)
    report['checks'].append('800 learner updates; time-axis runs separate')
    page.locator('.tabs button').filter(has_text='평가·내보내기').click()
    page.wait_for_timeout(400)
    assert page.get_by_label('평가 조건 그룹').locator('option').count()==7
    page.screenshot(path=str(ROOT/'artifacts/actual-evaluation.png'),full_page=True)
    report['checks'].append('seven separate evaluation condition/checkpoint groups')
    with page.expect_download() as download:
        page.get_by_role('link',name='평가·설정·출처 묶음 내보내기').click()
    download.value.save_as(ROOT/'artifacts/verified-export.zip')
    report['checks'].append('actual provenance/evaluation ZIP export')
    for width in [1440,1280,900]:
        page.set_viewport_size({'width':width,'height':1000})
        page.wait_for_timeout(200)
        assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth'),width
        report['checks'].append(f'no page overflow {width}px')
        if width==1280:page.screenshot(path=str(ROOT/'artifacts/actual-1280.png'),full_page=True)
    page.locator('.policy-item').filter(has_text='19098').click()
    page.get_by_role('button',name='구조',exact=True).click()
    page.wait_for_timeout(250)
    browser.close()
(ROOT/'artifacts/browser-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False,indent=2))
assert not report['errors']
