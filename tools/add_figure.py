"""Create a saved figure from a reviewable JSON spec; never execute a policy."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store
from backend.figures import create_figure
p=argparse.ArgumentParser();p.add_argument('--policy',required=True);p.add_argument('--spec',type=Path,required=True);args=p.parse_args();store=Store()
figure=create_figure(store,args.policy,json.loads(args.spec.read_text()),[store.root,Path.cwd()]);print(json.dumps(figure,ensure_ascii=False,indent=2))
