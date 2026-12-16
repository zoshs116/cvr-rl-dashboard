"""Check preservation and actual scene switching on the existing local page."""
import json
from pathlib import Path
import sys
import urllib.request

import numpy as np
import pyarrow.parquet as pq
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.core import Store
from backend.workspace_tree import get_workspace

STUDY = ROOT/'data/studies/two-9cm-wide-20261113'
OUT = ROOT/'artifacts/two-9cm-dashboard'
OUT.mkdir(parents=True, exist_ok=True)
PID = 'f59f4495a594ef2881fa'
PAGE = 'policy-'+PID
BASE = 'http://127.0.0.1:8765'
URL = f'{BASE}/?policy={PID}&page={PAGE}&view=signals'


def get(route):
    with urllib.request.urlopen(BASE+'/api'+route, timeout=180) as r:
        return json.load(r)


def main():
    store = Store(); report = {'checks': [], 'errors': [], 'scenes': []}
    policy = get('/policies/'+PID)
    assert [v['name'] for v in policy['policy_versions']] == ['지난 미팅때 최적', '이번 미팅용']
    assert len(policy['runs']) == 2
    before = json.loads((STUDY/'dashboard/WORKSPACE_BEFORE.json').read_text())
    after = get_workspace(store)
    assert {(n['id'], n['parent_id']) for n in before['nodes']} == {(n['id'], n['parent_id']) for n in after['nodes']}
    for run in policy['runs']:
        version = run['policy_version_id']
        old = json.loads((STUDY/'dashboard'/f'{version}_before.json').read_text())
        assert run['id'] == old['id'] and run['name'] == old['name']
        original = pq.read_table(old['data_file'])
        combined = pq.read_table(run['data_file'])
        assert combined.slice(0, original.num_rows).select(original.column_names).equals(original)
        assert run['identity_validation'] == old['identity_validation']
        assert run['media'][:len(old['media'])] == old['media']
        assert run['sensor_frames'][:len(old['sensor_frames'])] == old['sensor_frames']
        assert run['named_events'][:len(old['named_events'])] == old['named_events']
        for episode in run['episodes'][len(old['episodes']):]:
            env = episode['env']; ep = episode['episode']; key = f'{env}|{ep}'
            media = [m for m in run['media'] if m['env'] == env and m['episode'] == ep]
            frames = [f for f in run['sensor_frames'] if f['env'] == env and f['episode'] == ep]
            assert len(media) == 1 and media[0]['validation']['decoded_frames'] == 1251
            assert len(frames) == 626 and frames[0]['time_s'] == 3 and frames[-1]['time_s'] == 28
            assert [f['sequence'] for f in frames] == list(range(626))
            clock = get(f'/runs/{run["id"]}/clock?env={env}&episode={ep}')
            assert len(clock['points']) == 1251 and clock['points'][0][1] == 3 and clock['points'][-1][1] == 28
            scene = run['robot']['scene_boxes_by_episode'][key]
            tops = [round(b['center'][2]+b['half_size'][2], 8) for b in scene]
            assert tops == [0, -.09, -.18]
            assert scene[1]['half_size'][:2] == [.4, 1.5]
            sample = store.table(run['id'], env, ep, ['joint/FL_calf_joint/position', 'contact/FL', 'policy_input/235']).to_pydict()
            assert all(sample[n][0] is not None for n in ['joint/FL_calf_joint/position', 'policy_input/235'])
            assert sample['contact/FL'][0] is None and sample['contact/FL'][1] is not None
            for frame in [frames[0], frames[200], frames[-1]]:
                with np.load(frame['file']['path']) as z:
                    assert z['world_xyz'].shape == (21, 13, 3)
                    assert np.max(abs(z['world_xyz'][:, :, 2]-z['reference_height_m']-z['elevation_m'])) < 2e-6
            report['scenes'].append({'version': run['name'], 'episode': ep, 'label': episode['label'], 'frames': 1251})
    report['checks'].append('Same page, folder and two versions; original rows, media, sensors, events and IDs preserved')
    figures = get(f'/policies/{PID}/figures')
    assert len(figures) == 4
    for figure in figures[:2]:
        data = get(f'/policies/{PID}/figures/{figure["id"]}/json')
        values = [g['successes'] for g in data['groups']]
        assert values in [[12, 59], [12, 81]]
        assert [g['trials'] for g in data['groups']] == [128, 128]
    report['checks'].append('Two new population comparison charts; prior single-drop graphs retained')
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox', '--enable-unsafe-swiftshader'])
        page = browser.new_page(viewport={'width': 1680, 'height': 1100})
        page.on('pageerror', lambda error: report['errors'].append(str(error)))
        try:
            page.goto(URL, wait_until='domcontentloaded')
            expect(page.locator('h1')).to_contain_text('한 단·두 단 비교', timeout=30000)
            version_select = page.get_by_label('정책 버전', exact=True)
            expect(version_select.locator('option')).to_have_count(3)  # Includes 자료 선택.
            for version in ['ppo120', 'source250']:
                run = next(r for r in policy['runs'] if r['policy_version_id'] == version)
                version_select.select_option(run['id'])
                scenes = page.get_by_label('조건·장면', exact=True)
                expect(scenes.locator('option')).to_have_count(4 if version == 'ppo120' else 8)
                for episode in run['episodes'][-2:]:
                    scenes.select_option('0|'+episode['episode'])
                    page.wait_for_function("document.querySelector('video')?.readyState>=1 && Math.abs(document.querySelector('video').duration-25.02)<.03", timeout=60000)
                    assert page.locator('video').count() == 1
                    expect(page.locator('.notice').filter(has_text='실제 물리 맵은 한 단 뒤 평지')).to_have_count(0)
                    expect(page.locator('.notice').filter(has_text=episode['label'])).to_be_visible()
                    page.get_by_label('step 직접 입력', exact=True).fill('686')
                    page.wait_for_function("Math.abs(document.querySelector('video').currentTime-13.72)<.05", timeout=15000)
                report['checks'].append(version+': both new scenes load one full video and seek with the signal clock')
            expand = page.get_by_role('button', name='확대해서 분석', exact=True)
            if not expand.count():
                expand = page.get_by_role('button', name='크게 보기', exact=True).first
            expand.click(); dialog = page.get_by_role('dialog')
            expect(dialog).to_be_visible()
            expect(dialog.get_by_label('정책 버전', exact=True).locator('option')).to_have_count(2)
            expect(dialog.get_by_label('조건·장면', exact=True).locator('option')).to_have_count(8)
            dialog.get_by_label('조건·장면', exact=True).select_option('0|6')
            page.wait_for_function("!!document.querySelector('.rerun-host')?.dataset.recordingId", timeout=90000)
            page.screenshot(path=str(OUT/'expanded-two-drop.png'))
            page.keyboard.press('Escape')
            page.get_by_role('tab', name='센서', exact=True).click()
            expect(page.get_by_label('조건·장면', exact=True)).to_have_value('0|6')
            expect(page.locator('.sensor-workspace > .notice')).to_have_count(0)
            expect(page.get_by_text('3–28초 · 영상·신호·센서가 같은 원본 구간을 재생합니다.', exact=True)).to_be_visible()
            page.get_by_label('조건·장면', exact=True).select_option('0|0')
            expect(page.locator('.sensor-workspace > .notice').filter(has_text='물리 맵은 한 단 뒤 평지입니다.')).to_be_visible()
            page.get_by_label('조건·장면', exact=True).select_option('0|6')
            expect(page.locator('.sensor-workspace > .notice')).to_have_count(0)
            page.screenshot(path=str(OUT/'sensors-two-drop.png'))
            report['checks'].append('Expanded selectors work; sensor duration, terrain and mismatch notice follow the selected scene')
            page.get_by_role('button', name='학습·평가', exact=True).click()
            expect(page.get_by_text('9cm 두 단 · 엄격 지지 기준 + 최종 3초 유지', exact=True)).to_be_visible()
            page.wait_for_function("[...document.querySelectorAll('.figure-image img')].length===4 && [...document.querySelectorAll('.figure-image img')].every(i=>i.complete&&i.naturalWidth>0)", timeout=60000)
            page.screenshot(path=str(OUT/'two-drop-comparison.png'), full_page=True)
            assert not report['errors'], report['errors']
            report['status'] = 'passed'
        finally:
            (OUT/'validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
            browser.close()
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
