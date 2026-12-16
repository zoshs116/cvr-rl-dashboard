"""One V5.4 navigation page; all recordings remain inside the policy."""
import copy
import json
from backend.workspace_tree import get_workspace


def ensure_single_page(store, policy_id, run_id):
    get_workspace(store)
    with store.lock, store.connect() as connection:
        row = connection.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()
        state = json.loads(row[0])
        before = copy.deepcopy(state)
        pages = [node for node in state['nodes'] if node.get('target', {}).get('policy_id') == policy_id]
        page = next((node for node in pages if node['name'] == '시뮬 · 기립·전후진·회전'), None)
        if page is None:
            page = next((node for node in pages if node.get('target', {}).get('run_id') == run_id), None)
        if page is None:
            page = pages[0]
        removed_ids = {node['id'] for node in pages if node is not page}
        page.update(name='시뮬 · 기립·전후진·회전', parent_id=None)
        page['target'] = {
            'policy_id': policy_id, 'view': 'signals', 'run_id': run_id,
            'env': '0', 'episode': '0', 'step': 200,
            'state': {'joint': 'FR_calf_joint', 'replayOpen': True,
                      'analysis': {'questionId': 'tracking', 'smoothing': 0, 'columns': '2'}},
        }
        state['nodes'] = [node for node in state['nodes'] if node['id'] not in removed_ids]
        for folder in list(state['nodes']):
            if folder['kind'] == 'folder' and folder['name'] == 'V5.4 · 평지 / Point-LIO':
                if not any(node.get('parent_id') == folder['id'] for node in state['nodes']):
                    state['nodes'].remove(folder)
                    removed_ids.add(folder['id'])
        if state.get('last_created_id') in removed_ids:
            state['last_created_id'] = page['id']
        if state != before:
            state['revision'] += 1
            connection.execute('UPDATE workspace_tree SET document=? WHERE id=1',
                               (json.dumps(state, ensure_ascii=False),))
        return {'before': before, 'page': page, 'removed_ids': sorted(removed_ids), 'after': state}
