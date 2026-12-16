"""Measured API latency and import-time hashes, on this machine only."""
import json
import statistics
import time
import urllib.request
from pathlib import Path
from backend.core import Store,DATA,digest

root=Path(__file__).resolve().parents[1]
paths={
 'snapshot_1300_rows':'/api/runs/a791c0f989349f2c3790/snapshot?env=1&episode=0&step=230',
 'signals_1300_rows':'/api/runs/a791c0f989349f2c3790/signals?env=1&episode=0&fields=reward_total,z,vx_body',
}
report={'method':'5 warmups + 40 sequential HTTP requests per endpoint; loopback; existing imported data; no training run','latency_ms':{}}
for name,path in paths.items():
 timings=[]
 for i in range(45):
  start=time.perf_counter()
  with urllib.request.urlopen('http://127.0.0.1:8765'+path,timeout=10) as response:
   assert response.status==200;response.read()
  if i>=5:timings.append((time.perf_counter()-start)*1000)
 timings.sort()
 report['latency_ms'][name]={'n':len(timings),'p50':round(statistics.median(timings),2),'p95':round(timings[int(len(timings)*.95)-1],2)}
store=Store(DATA)
with store.connect() as connection:
 files=[dict(row) for row in connection.execute('SELECT * FROM files')]
checked=0;mismatched=[]
for row in files:
 path=Path(row['path'])
 if path.suffix.lower() in ['.onnx','.yaml','.yml','.csv','.json','.npz']:
  checked+=1
  if not path.exists() or digest(path)!=row['sha256']:mismatched.append(str(path))
report['source_hashes']={'checked':checked,'mismatched':mismatched,'meaning':'Current bytes match registered import-time hash; not a full repository diff.'}
(root/'artifacts/local-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False,indent=2))
assert not mismatched
