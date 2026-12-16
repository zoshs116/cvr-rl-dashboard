"""Append the verified two-drop scenes to the two existing version records.

Keep run/page IDs, original tables, clips, annotations and one-drop evaluations.
Build replacement tables first, then publish both run documents in one commit.
"""
from pathlib import Path
import copy
import json
import sqlite3
import sys

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.core import Store, digest, dumps, uid
from backend.figures import create_figure, list_figures
from backend.media_validation import validate_media
from backend.workspace_tree import get_workspace, apply_action

STUDY = ROOT / 'data/studies/two-9cm-wide-20261113'
PID = 'f59f4495a594ef2881fa'
TAG = 'two-9cm-wide-20261113'
JOINTS = [f'{leg}_{joint}_joint' for leg in ['FR', 'FL', 'RR', 'RL'] for joint in ['hip', 'thigh', 'calf']]
SCOPE = '같은 지형·시작 조건·판정으로 기존 전체 실행 시스템을 비교했습니다. 이전은 CPU MuJoCo float64, 현재는 MuJoCo-Warp GPU float32이며 원래 명령 로직을 유지했습니다. 가중치만의 효과를 분리한 비교는 아닙니다.'
CRITERION = '엄격한 연속 지지 기준입니다. 앞발 합산 하중이 체중의 25% 미만, 뒷발 하중이 20% 초과, 또는 물구나무 자세 지표가 0.3 미만인 구간이 40ms 이상 이어지면 이후 회복해도 기준 미달입니다. 두 단 순차 지지 후 마지막 평지에서 1초 확인과 추가 2초 유지를 요구합니다. 첫 단 정지·재출발은 요구하지 않으며, 낙상 여부와 구분합니다.'


def case_label(case):
    if case['final_plus_two_seconds']:
        return '9cm 두 단 · 하강·연속 지지 기준 충족'
    if case['physical_fall_time_s'] is not None:
        return '9cm 두 단 · 낙상'
    if case['two_levels_continuous']:
        return '9cm 두 단 · 하강 완료 · 연속 지지 기준 미달'
    return '9cm 두 단 · 두 단 도달 · 연속 지지 기준 미달' if case['second_level_both_ordered'] else '9cm 두 단 · 하강 미완료'


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(value))


def boxes():
    return [
        dict(name='upper_tread', center=[-1.75, 0, -.2], half_size=[2.25, 1.5, .2], color=[175, 184, 195]),
        dict(name='stair_1', center=[.9, 0, -.29], half_size=[.4, 1.5, .2], color=[192, 204, 216]),
        dict(name='lower_floor', center=[0, 0, -.205], half_size=[20, 20, .025], color=[224, 234, 242]),
    ]


def extract(version, case, cache):
    folder = Path(case['source_folder'])
    if str(folder) not in cache:
        with np.load(folder / 'TRACE.npz') as z:
            cache[str(folder)] = {k: z[k] for k in z.files if k != 'states'}
    z = cache[str(folder)]
    i = case['case']
    high = z['high'][i].copy()
    obs = z['obs'][:, i].copy()
    if version == 'ppo120':
        m = z['mechanical'][:, i].copy()
        pose = z['input_pose'][:, i].copy()
        grid = z['grid_world'][:, i, :, :3].copy()
        reference = z['grid_reference'][:, i].copy()
    else:
        runtime = json.loads((folder / 'RUNTIME.json').read_text())
        high[:, 84:86] = z['forces'][i, :, [1, 0]].T
        high[:, 94:96] = z['forces'][i, :, [6, 7]].T
        high[:, 91] = z['forces'][i, :, 8]
        q = z['qpos'][:, i]
        v = z['qvel'][:, i]
        m = np.zeros((len(obs), 64))
        m[:, :7] = q[:, :7]
        m[:, 13:25] = q[:, runtime['qpos_addresses']]
        m[:, 25:37] = v[:, runtime['qvel_addresses']]
        # Exact packet cached by the original frontend: q,dq,quat,pos,...
        packet = z['input_packet'][:, i]
        pose = np.c_[packet[:, 28:31], packet[:, 24:28]]
        quat = pose[:, 3:7] / np.linalg.norm(pose[:, 3:7], axis=1, keepdims=True)
        w, x, y, zz = quat.T
        lateral = np.c_[2*(x*y-w*zz), 1-2*(x*x+zz*zz)]
        lateral /= np.maximum(np.linalg.norm(lateral, axis=1, keepdims=True), 1e-9)
        forward = np.c_[lateral[:, 1], -lateral[:, 0]]
        lx = np.repeat(np.arange(21, dtype=np.float32)*np.float32(.05)-np.float32(.25), 13)
        ly = np.tile(np.arange(13, dtype=np.float32)*np.float32(.05)-np.float32(.30), 21)
        xy = pose[:, None, :2] + lx[None, :, None]*forward[:, None, :] + ly[None, :, None]*lateral[:, None, :]
        levels = np.where(xy[:, :, 0] < .5, 0, np.clip(np.floor((xy[:, :, 0]-.5)/.8)+1, 1, 2))
        geometry = -.09 * levels
        reference = geometry.max(1)
        assert np.max(abs((geometry-reference[:, None])*5-obs[:, 235:508])) < 2e-6, 'grid does not match actual input'
        grid = np.concatenate([xy, (reference[:, None]+obs[:, 235:508]/5)[:, :, None]], axis=2)
    assert len(obs) == 1251 and high.shape == (12500, 96)
    assert np.max(abs(grid[:, :, 2] - (reference[:, None]+obs[:, 235:508]/5))) < 2e-6
    return dict(m=m, obs=obs, pose=pose, grid=grid, reference=reference, high=high,
                actions=z['actions'][:, i], residual=z['residual_obs'][:, i] if version == 'source250' else None)


def prepare_run(store, original):
    run = copy.deepcopy(original)
    version = run['policy_version_id']
    assert not run.get('metadata', {}).get('attached_studies', {}).get(TAG), 'already attached'
    folder = STUDY / 'dashboard' / version
    folder.mkdir(parents=True, exist_ok=True)
    source_table = pq.read_table(run['data_file'])  # Raw persisted columns; no virtual derived fields.
    names = list(source_table.column_names)
    specs = {s['name']: copy.deepcopy(s) for s in run['signals']}
    metadata = run['metadata']
    fields = ['context', 'conditions', 'analysis_window_s', 'paired_playback', 'sensor_note', 'sensor_world_overlay']
    scene_contexts = metadata.setdefault('scene_contexts', {})
    for episode in run['episodes']:
        key = f"{episode['env']}|{episode['episode']}"
        scene_contexts.setdefault(key, {k: copy.deepcopy(metadata[k]) for k in fields if k in metadata})
        label = metadata['episode_labels'][key]
        if not label.startswith('한 단 · '):
            label = '한 단 · ' + label
        metadata['episode_labels'][key] = episode['label'] = label
    parts = [source_table]
    sensors = []
    source_refs = []
    cache = {}
    for outcome in ['success', 'failure']:
        episode = str(max(int(e['episode']) for e in run['episodes']) + 1)
        key = '0|' + episode
        video_root = STUDY / 'videos' / f'{version}_{outcome}'
        case = json.loads((video_root / 'CASE.json').read_text())
        video_meta = json.loads((video_root / 'VIDEO.json').read_text())
        assert digest(Path(case['source_folder'])/'TRACE.npz') == video_meta['source_trace_sha256']
        assert digest(video_root/'mujoco.mp4') == video_meta['video_sha256']
        assert bool(case['final_plus_two_seconds']) == (outcome == 'success')
        raw = extract(version, case, cache)
        n = len(raw['obs'])
        times = 3 + np.arange(n)*.02
        blocks = raw['high'].reshape(-1, 10, 96)
        columns = {name: np.full(n, np.nan) for name in names if not name.startswith('_')}

        def add(name, values, label=None, unit='', category='사건'):
            columns[name] = np.asarray(values)
            if name not in specs:
                specs[name] = dict(name=name, display_name=label or name, unit=unit, category=category,
                                   scope='transition', provenance='derived', description=CRITERION)

        def previous(values):
            return np.r_[np.nan, values]

        m = raw['m']; obs = raw['obs']
        add('time_s', times)
        for j, axis in enumerate('xyz'):
            add('base/'+axis, m[:, j])
            add('base/v'+axis, previous(blocks[:, -1, 5+j]))
            add('base/w'+axis, previous(blocks[:, -1, 8+j]))
        for j, axis in enumerate('xyzw'):
            add('base/q'+axis, m[:, [4, 5, 6, 3][j]])
        add('base/gravity_x', previous(blocks[:, -1, 12]))
        for j, joint in enumerate(JOINTS):
            target = previous(blocks[:, -1, 56+j])
            for quantity, values in [('position', m[:, 13+j]), ('velocity', m[:, 25+j]),
                                     ('target', target), ('error', target-m[:, 13+j]),
                                     ('torque', previous(blocks[:, -1, 68+j]))]:
                add(f'joint/{joint}/{quantity}', values)
        for leg, index in [('FR', 85), ('FL', 84), ('RR', 94), ('RL', 95)]:
            add('contact/'+leg, previous(blocks[:, :, index].mean(1)))
            add('contact/'+leg+'_peak', previous(blocks[:, :, index].max(1)))
        for leg, index in [('FL', 16), ('FR', 24)]:
            for j, axis in enumerate('xyz'):
                add(f'foot/{leg}/position_{axis}', previous(blocks[:, -1, index+j]))
                add(f'foot/{leg}/velocity_{axis}', previous(blocks[:, -1, index+3+j]))
        add('contact/body_floor', previous(blocks[:, :, 91].mean(1)))
        add('task/height_m', np.full(n, .09))
        for j in range(12):
            add(f'action/raw/{j:02d}', np.r_[raw['actions'][:, j], np.nan])
        for j in range(547):
            add(f'policy_input/{j:03d}', obs[:, j])
        if raw['residual'] is not None:
            for j in range(raw['residual'].shape[1]):
                add(f'residual_input/{j:03d}', raw['residual'][:, j])
        for kind, values in [('min', obs[:, 235:508].min(1)/5), ('max', obs[:, 235:508].max(1)/5)]:
            add('height_grid/'+kind, values)
        event_times = [
            ('first', max(case['first_foot_support_times_s']) if case['first_level_both'] else None, '첫 단 · 양발 지지'),
            ('second', case['two_levels_time_s'], '둘째 단 · 양발 지지'),
            ('balance', case['final_one_second_time_s'], '마지막 평지 · 1초 자세 확인'),
            ('retained', case['retention_confirmed_time_s'], '추가 2초 유지 확인'),
            ('lost', case['support_or_pose_loss_time_s'], '지지·자세 이탈'),
        ]
        for event, stamp, label in event_times:
            add('phase/two9/'+event, (times >= stamp).astype(float) if stamp is not None else np.zeros(n), label, 'bool')
            if stamp is not None:
                run['named_events'].append(dict(env='0', episode=episode, step=int(np.argmin(abs(times-stamp))),
                                                label=label, origin='verified_two_drop_2ms_scoring', physical_time_s=stamp))
        part = pa.table({'_step': np.arange(n), '_time': times, '_env': ['0']*n, '_episode': [episode]*n,
                         **{name: pa.array(value, mask=~np.isfinite(value), type=pa.float64()) for name, value in columns.items()}})
        parts.append(part)
        label = case_label(case)
        run['episodes'].append(dict(env='0', episode=episode, count=n, label=label))
        metadata['episode_labels'][key] = label
        metadata['scene_assessments'].append(dict(episode=episode, label=label, study=TAG, **case))
        scene_contexts[key] = dict(
            context='9cm + 9cm 두 단 연속 하강 · 같은 평가의 전체 영상·자세·신호',
            conditions={'terrain': '9cm 두 단 → 평지', '단차 높이': '9cm + 9cm', '디딤면 깊이': '80cm',
                        '좌우 폭': '3m', 'friction': .4, 'physics_dt': .002, 'control_dt': .02},
            analysis_window_s=[3, 28], paired_playback={'start_time_s': 3., 'end_time_s': 28.},
            display_note=label+' · '+CRITERION,
            sensor_note='실제 실행에서 정책에 전달된 21×13 높이 입력입니다. 간격 5cm, 크기 1×0.6m이며 두 단 9cm 물리 맵과 대조했습니다. 50Hz 원본 중 표시용 25Hz를 저장했습니다. 실물 라이다 측정값은 아닙니다.',
            sensor_world_overlay={'verified': True, 'surface_matches_physics': True, 'world_frame': 'world',
                                  'pose_source': 'exact cached policy input packet', 'height_source': 'recorded policy input / 5 + original terrain maximum'})
        run['robot']['scene_boxes_by_episode'][key] = boxes()
        clock = list(zip(range(n), times.tolist()))
        clip = dict(video_meta, source='MuJoCo', label=label, env='0', episode=episode, start_time=3.,
                    width=1280, height=720, playback_rate=1, alignment='same_evaluation_state_full_horizon')
        clip['validation'] = validate_media(video_root/'mujoco.mp4', clip, clock)
        clip['file'] = store.register_file(PID, video_root/'mujoco.mp4')
        clip['id'] = uid(run['id'], clip['file']['path'], clip['file']['sha256'])
        clip['time_mapping'] = 'source_seconds'
        run['media'].append(clip)
        for k in range(0, n, 2):
            path = folder/'height_input'/episode/f'{k:04d}.npz'
            path.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(path, elevation_m=obs[k, 235:508].reshape(21, 13)/5,
                                x=np.arange(21)*.05-.25, y=np.arange(13)*.05-.30,
                                world_xyz=raw['grid'][k].reshape(21, 13, 3), reference_height_m=raw['reference'][k],
                                input_pose_wxyz=raw['pose'][k])
            sensors.append(dict(id='policy_height', kind='elevation', role='policy_input', env='0', episode=episode,
                                step=k, time_s=float(times[k]), unit='m', frame_id='world', clock_id='mujoco_physical',
                                sequence=k//2, source_step=k, tolerance_steps=1, resolution=[21, 13], file=store.register_file(PID, path)))
        source_refs += [store.register_file(PID, video_root/'CASE.json'), store.register_file(PID, video_root/'VIDEO.json')]
        print('PREPARED_SCENE', version, episode, label, flush=True)
    table = pa.concat_tables(parts, promote_options='default')
    output = folder/'combined_trace.parquet'
    tmp = output.with_suffix('.tmp')
    pq.write_table(table, tmp, compression='zstd'); tmp.replace(output)
    run['original_sources'] = [run['source']]
    run['source'] = store.register_file(PID, output)
    run['data_file'] = str(output)
    run['rows'] = table.num_rows
    run['signals'] = [{**specs[name], 'invalid_count': table[name].null_count} for name in table.column_names if not name.startswith('_')]
    run['sensor_frames'] += sensors
    run['revision'] = int(run.get('revision', 0))+1
    run['session_sources'] = [run['session_manifest'], *source_refs]
    metadata['attached_studies'] = {**metadata.get('attached_studies', {}), TAG: {'source': str(STUDY/'SUMMARY.json'), 'new_scenes': 2}}
    metadata['context'] = '한 단·두 단 하강 비교 · 각 장면에 해당하는 영상·자세·신호·높이 입력'
    write(folder/'run.json', run)
    return run


def register_results(store, policy, summary):
    references = [store.register_file(PID, STUDY/name) for name in ['SUMMARY.json', 'PLAN.json', 'FINAL_VALIDATION.json', 'ACTUAL_GPU_MODEL_RAYS.json']]
    counts = {}
    for version, doc in summary['versions'].items():
        selected = next(v for v in policy['policy_versions'] if v['id'] == version)
        c = doc['counts']; n = doc['n']
        result = dict(name=selected['name'], version=version, model_sha256=selected['model_source']['sha256'],
                      seed='83723000 / 83724000', trials=n, successes=c['final_plus_two_seconds'],
                      protocol={'condition_id': TAG, 'condition_label': '9cm 두 단 · 디딤면 80cm · 좌우 3m',
                                'envs': n, 'checkpoint_matches_selected': True, 'success_definition': CRITERION,
                                'comparison_scope': SCOPE, 'groups': [83723000, 83724000]},
                      metrics={'two9_continuous': 100*c['two_levels_continuous']/n,
                               'two9_final_retained': 100*c['final_plus_two_seconds']/n}, sources=references)
        target = STUDY/'dashboard'/f'EVALUATION_{version}.json'; write(target, result)
        store.save_evaluation(PID, target, result)
        counts[version] = c
    existing = {f['title']: f for f in list_figures(store, PID)}
    # Newest figures appear first: create retention last.
    for metric, title, definition in [
        ('two_levels_continuous', '9cm 두 단 · 엄격 지지 기준으로 연속 통과', CRITERION),
        ('final_plus_two_seconds', '9cm 두 단 · 엄격 지지 기준 + 최종 3초 유지', CRITERION),
    ]:
        if title in existing:
            continue
        figure = create_figure(store, PID, dict(kind='success_rate', title=title,
                               caption='각 버전 새 평가 128회. 선택한 성공·실패 영상은 예시이며 성공률의 분모가 아닙니다. '+SCOPE,
                               condition='9cm + 9cm · 디딤면 80cm · 좌우 폭 3m · μ=0.4',
                               success_definition=definition, source_note='2026-11-13 실제 맵 검증 후 평가. '+str(STUDY/'SUMMARY.json'),
                               groups=[{'label': v['name'], 'successes': counts[v['id']][metric], 'trials': 128} for v in policy['policy_versions']]), [STUDY])
        figure['sources'] = references
        with store.connect() as conn:
            conn.execute('UPDATE figures SET document=? WHERE id=?', (dumps(figure), figure['id']))


def main():
    validation = json.loads((STUDY/'FINAL_VALIDATION.json').read_text())
    assert validation['weights_unchanged'] and validation['actual_gpu_model_surfaces_verified']
    summary = json.loads((STUDY/'SUMMARY.json').read_text())
    assert all(doc['n'] == 128 for doc in summary['versions'].values())
    store = Store(); policy = store.policy(PID)
    originals = store.runs(PID)
    assert len(originals) == 2 and {r['policy_version_id'] for r in originals} == {'ppo120', 'source250'}
    assert [v['name'] for v in policy['policy_versions']] == ['지난 미팅때 최적', '이번 미팅용']
    before = get_workspace(store)
    backup = STUDY/'dashboard'/'catalog_before.sqlite3'
    backup.parent.mkdir(parents=True, exist_ok=True)
    if not backup.exists():
        with store.connect() as conn:
            target = sqlite3.connect(backup); conn.backup(target); target.close()
        write(STUDY/'dashboard/WORKSPACE_BEFORE.json', before)
        for run in originals:
            write(STUDY/'dashboard'/f"{run['policy_version_id']}_before.json", run)
    if not all(r['metadata'].get('attached_studies', {}).get(TAG) for r in originals):
        prepared = [prepare_run(store, r) for r in originals]
        with store.lock, store.connect() as conn:
            conn.execute('BEGIN IMMEDIATE')
            for original, run in zip(originals, prepared):
                current = json.loads(conn.execute('SELECT document FROM runs WHERE id=?', (original['id'],)).fetchone()[0])
                assert current == original, 'record changed while preparing; do not overwrite'
                conn.execute('UPDATE runs SET document=? WHERE id=?', (dumps(run), run['id']))
    policy['name'] = '계단 하강 · 한 단·두 단 비교'
    policy['description'] = '지난 미팅때 최적과 이번 미팅용의 한 단 7·8·9cm 및 두 단 9cm 하강을 영상·신호·성공률로 비교합니다.'
    policy['evaluation_labels'].update({
        'two9_continuous': {'display_name': '9cm 두 단 · 연속 통과율 (%)', 'unit': '%'},
        'two9_final_retained': {'display_name': '9cm 두 단 · 통과 후 3초 유지율 (%)', 'unit': '%'},
    })
    store.save_policy(policy)
    register_results(store, policy, summary)
    pages = [n for n in before['nodes'] if n.get('target', {}).get('policy_id') == PID]
    assert len(pages) == 1
    apply_action(store, dict(op='rename', id=pages[0]['id'], name=policy['name']))
    after = get_workspace(store)
    assert {(n['id'], n['parent_id']) for n in before['nodes']} == {(n['id'], n['parent_id']) for n in after['nodes']}
    assert len(store.runs(PID)) == 2
    write(STUDY/'dashboard/REGISTERED.json', {'policy_id': PID, 'page_id': pages[0]['id'],
          'runs': [{'id': r['id'], 'version': r['policy_version_id'], 'scenes': len(r['episodes'])} for r in store.runs(PID)],
          'new_policy_versions': 0, 'new_pages': 0, 'existing_single_drop_scenes_preserved': True})
    print((STUDY/'dashboard/REGISTERED.json').read_text(), flush=True)


if __name__ == '__main__':
    main()
