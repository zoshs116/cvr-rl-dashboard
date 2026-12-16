"""Optional CPU capture equivalence check. Requires an existing PyTorch env.
Does not install packages or execute a user's training policy.
"""
import copy
import json
from pathlib import Path
import tempfile
import torch
from collector.recorder import Recorder

torch.manual_seed(42)
base=torch.nn.Sequential(torch.nn.Linear(4,8),torch.nn.BatchNorm1d(8),torch.nn.ReLU(),torch.nn.Dropout(.3),torch.nn.Linear(8,2)).train()
monitored=copy.deepcopy(base)
x=torch.randn(5,4)
state=torch.random.get_rng_state().clone()
y=base(x);y.sum().backward();after=torch.random.get_rng_state().clone()
with tempfile.TemporaryDirectory(prefix='policy-inspector-torch-') as directory:
 with Recorder(directory) as recorder:
  recorder.attach(monitored,['0','4'],capture_gradients=True)
  torch.random.set_rng_state(state)
  actual=monitored(x);actual.sum().backward()
  recorded_rng=torch.random.get_rng_state().clone()
  recorder.record(step=0,observations=x[0],action=actual[0])
  recorder.record_update(update=0,metrics={'loss':actual.detach().sum()})
 report={
  'device':'CPU','fixture':'Linear/BatchNorm/ReLU/Dropout/Linear; training mode; same RNG snapshot',
  'output_equal':torch.equal(y,actual),
  'rng_equal':torch.equal(after,recorded_rng),
  'buffers_equal':all(torch.equal(a,b) for a,b in zip(base.buffers(),monitored.buffers())),
  'gradients_equal':all(torch.equal(a.grad,b.grad) for a,b in zip(base.parameters(),monitored.parameters())),
  'hooks_removed':all(not m._forward_hooks for m in monitored.modules()) and all(not p._backward_hooks for p in monitored.parameters()),
  'recording_closed':json.loads((Path(directory)/'recording.json').read_text())['closed'],
 }
root=Path(__file__).resolve().parents[1]
(root/'artifacts/torch-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False,indent=2))
assert all(value for value in report.values())
