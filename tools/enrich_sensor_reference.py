"""Add verified provenance to the application's reference metadata only."""
from pathlib import Path
import json
from backend.core import Store,digest

EXPECTED='096cc84cb4bb76ac663ff7916535191117e13ccd076ac5801c23f764aab263e1'
root=Path(__file__).resolve().parents[1];store=Store(root/'data')
summary=Path('/home/hyeon/HandStand/artifacts/lidar_analysis/go2_handstand_flat_elevation/memory_summary.json')
source=json.loads(summary.read_text())
assert source['memory_window_s']==[2.,55.] and source['target_offset_s']==55. and source['scans']==350
context={'title':'Point-LIO 실기 평지 · 누적 높이 맵','origin':'별도 Go2 실기 LiDAR + Point-LIO 기록',
 'capture_window_s':source['memory_window_s'],'anchor_time_s':source['target_offset_s'],'accumulated_scans':source['scans'],
 'frame_label':'55초 몸체 위치 기준 · 수평 정렬 좌표',
 'height_reference':'각 셀 평균 높이에서 전체 유효 셀의 중앙값을 뺀 값',
 'hit_count_meaning':'각 셀에 누적한 LiDAR 측정점 수',
 'relationship':'이 자료는 현재 계단 실행의 정책 입력이 아닙니다. 별도 평지 캡처입니다.',
 'overlay_note':'현재 계단 실행과 시간·공통 좌표 변환·동일 지형 근거가 없어 자동으로 겹치지 않습니다.',
 'evidence':{'summary_path':str(summary),'summary_sha256':digest(summary),'source_npz_sha256':EXPECTED}}
before=[];changed=[]
for policy in store.policies():
 for run in store.runs(policy['id']):
  if run.get('source',{}).get('sha256')!=EXPECTED:continue
  assert digest(Path(run['source']['path']))==EXPECTED
  assert run['metadata'].get('role')=='reference' and run['metadata'].get('time_alignment')=='not_aligned'
  before.append(run)
backup=root/'artifacts/v7-reference-metadata-before.json'
if not backup.exists():backup.write_text(json.dumps(before,ensure_ascii=False,indent=2))
for run in before:
 run['metadata']={**run['metadata'],'source_context':context};store.save_run(run);changed.append(run['id'])
print(json.dumps({'updated_reference_metadata':changed,'original_arrays_unchanged':True},ensure_ascii=False))
