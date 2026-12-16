"""Correct threshold/fall wording without changing trials, scores or signals."""
from pathlib import Path
import copy
import json
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.core import Store, dumps, digest, uid
from backend.figures import list_figures, _render
from backend.media_validation import validate_media
from tools.register_two_9cm_wide import STUDY, PID, TAG, CRITERION, case_label, write


def annotate(case, version):
    folder = STUDY/'videos'/f'{version}_failure'
    source = folder/'mujoco.mp4'
    output = folder/'mujoco_criteria_clarified.mp4'
    if not output.exists():
        text = 'TWO DROPS COMPLETED' if case['two_levels_continuous'] else 'TWO LEVELS REACHED'
        text += ' | SUPPORT THRESHOLD MISSED | NO FALL DETECTED'
        filters = ('drawbox=x=0:y=44:w=1280:h=58:color=0xf6f8fa:t=fill,'
                   'drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:'
                   f'text={text}:x=20:y=61:fontsize=19:fontcolor=0x1c2834')
        subprocess.run(['/usr/bin/ffmpeg', '-v', 'error', '-nostdin', '-i', str(source), '-vf', filters,
                        '-an', '-c:v', 'libx264', '-crf', '17', '-preset', 'fast', '-threads', '2',
                        '-movflags', '+faststart', '-y', str(output)], check=True)
    return output, dict(original_video_path=str(source), original_video_sha256=digest(source),
                        corrected_video_sha256=digest(output), annotation_only=True,
                        case_id=case['case_id'], counts_changed=False, signal_data_changed=False)


def main():
    store = Store(); report = {'changes': [], 'counts_changed': False, 'signal_data_changed': False}
    originals = store.runs(PID)
    backup = STUDY/'dashboard/criteria_before'
    backup.mkdir(exist_ok=True)
    for original in originals:
        version = original['policy_version_id']; run = copy.deepcopy(original)
        if not (backup/f'{version}.json').exists():
            write(backup/f'{version}.json', original)
        for case in run['metadata']['scene_assessments']:
            if case.get('study') != TAG:
                continue
            episode = case['episode']; key = '0|'+episode; label = case_label(case)
            case['label'] = label
            ep = next(e for e in run['episodes'] if e['episode'] == episode)
            ep['label'] = run['metadata']['episode_labels'][key] = label
            context = run['metadata']['scene_contexts'][key]
            note = ''
            if case['physical_fall_time_s'] is None:
                note = '이 사례에 낙상 판정은 없습니다. '
            if version == 'source250' and not case['final_plus_two_seconds']:
                note += '물리 시각 18.454–18.494초에 앞발 합산 하중이 체중의 25% 아래로 40ms 감소했습니다. 자세 지표와 뒷발 접촉 조건은 정상이며 이후 앞발 지지를 회복했습니다. '
            context['display_note'] = label+' · '+note+CRITERION
            context['outcome_facts'] = {'two_levels_reached': case['second_level_both_ordered'],
                                        'continuous_two_levels': case['two_levels_continuous'],
                                        'strict_final_criterion_met': case['final_plus_two_seconds'],
                                        'physical_fall_detected': case['physical_fall_time_s'] is not None}
            for event in run['named_events']:
                if event['episode'] == episode and event.get('label') == '지지·자세 이탈':
                    event['label'] = '연속 지지 기준 미달' if version == 'ppo120' else '앞발 하중 기준 미달 · 낙상 아님'
            clip = next(m for m in run['media'] if m['episode'] == episode)
            clip['label'] = label
            if not case['final_plus_two_seconds'] and case['physical_fall_time_s'] is None:
                output, provenance = annotate(case, version)
                clip['file'] = store.register_file(PID, output)
                clip.update(path=str(output), id=uid(run['id'], str(output), digest(output)), **provenance)
                clip['video_sha256'] = digest(output)
                clip['validation'] = validate_media(output, clip, list(zip(range(1251), [3+k*.02 for k in range(1251)])))
                write(output.with_suffix('.json'), provenance)
            report['changes'].append({'version': version, 'episode': episode, 'label': label})
        run['revision'] = int(run.get('revision', 0))+1
        assert run['data_file'] == original['data_file']
        store.save_run(run)
        write(STUDY/'dashboard'/version/'run.json', run)
    for evaluation in store.evaluations(PID):
        if evaluation.get('protocol', {}).get('condition_id') == TAG:
            evaluation['protocol']['success_definition'] = CRITERION
            evaluation['protocol']['metric_scope'] = '엄격 지지 기준 충족률. 단순 하강 성공률·낙상률과 구분.'
            write(Path(evaluation['source']), evaluation)
            with store.connect() as conn:
                conn.execute('UPDATE evaluations SET document=? WHERE id=?', (dumps(evaluation), evaluation['id']))
    titles = {'9cm 두 단 · 하강 후 3초 자세 유지': '9cm 두 단 · 엄격 지지 기준 + 최종 3초 유지',
              '9cm 두 단 · 지지·자세 유지하며 연속 통과': '9cm 두 단 · 엄격 지지 기준으로 연속 통과'}
    for figure in list_figures(store, PID):
        if figure['title'] not in titles:
            continue
        folder = store.root/'figures'/figure['id']
        shutil.copytree(folder, backup/figure['id'], dirs_exist_ok=True)
        data = json.loads((folder/'data.json').read_text())
        figure['title'] = titles[figure['title']]
        figure['caption'] = '엄격한 연속 지지 기준 충족률입니다. 짧은 접촉 감소도 미달 처리하므로 단순 하강 성공률·낙상률로 해석하지 않습니다. '+figure['caption']
        figure['success_definition'] = CRITERION
        data['figure'] = figure
        for key in ['title', 'caption', 'success_definition']:
            data['spec'][key] = figure[key]
        write(folder/'data.json', data)
        _render(folder, data, 'time', '')
        with store.connect() as conn:
            conn.execute('UPDATE figures SET document=? WHERE id=?', (dumps(figure), figure['id']))
    assert len(store.runs(PID)) == len(originals) == 2
    write(STUDY/'dashboard/CRITERIA_CLARIFIED.json', report)
    print(dumps(report))


if __name__ == '__main__':
    main()
