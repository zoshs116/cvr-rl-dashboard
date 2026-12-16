import json
import pytest

from backend.core import Store
from backend.sharing import SceneChoice, ShareRequest, export_snapshot, settings
from examples.arm.create import create
from tools.prepare_share_viewer import prepare


def test_example_tracks_target_and_previews_offline(tmp_path, monkeypatch):
    for name in ('ENDPOINT', 'BUCKET', 'ACCESS_KEY_ID', 'SECRET_ACCESS_KEY'):
        monkeypatch.delenv('CVR_R2_' + name, raising=False)
    store = Store(tmp_path / 'workspace')
    run = create(store)
    raw = store.table(run['id'], '0', '0').to_pydict()
    assert run['rows'] == 201 and len(run['sensor_frames']) == 21
    assert raw['_time'][50] == 1 and raw['q'][50] == 0
    assert raw['target'][50] == raw['error'][50] == 0.8
    assert raw['error'][51] == pytest.approx(0.72)
    assert raw['reward_total'][50] == pytest.approx(0.36)
    assert not settings(store)['publish_ready']
    snapshot = export_snapshot(store, ShareRequest(
        policy_id=run['policy_id'], title='합성 예제',
        scenes=[SceneChoice(run_id=run['id'], step=50)], include_video=False))
    scene = json.loads((store.root / 'shares' / snapshot['scenes'][0]['data']).read_text())
    assert scene['recording'] and scene['signals'] and scene['initial_step'] == 50
    assert scene['bookmarks'][0]['label'] == '목표 변경'
    with pytest.raises(FileExistsError):
        create(store)


def test_personal_viewer_is_unlinked_and_never_overwritten(tmp_path):
    output = tmp_path / 'share'
    prepare(output)
    config = output / 'viewer/public/config.json'
    assert json.loads(config.read_text()) == {'dataBase': ''}
    worker = json.loads((output / 'worker/wrangler.jsonc').read_text())
    assert worker['vars']['VIEWER_ORIGIN'].endswith('.invalid')
    assert 'account_id' not in worker
    assert not any(p.name in {'.git', '.vercel', '.wrangler', '.env', 'data'} for p in output.rglob('*'))
    config.write_text('local edit')
    with pytest.raises(FileExistsError):
        prepare(output)
    assert config.read_text() == 'local edit'
