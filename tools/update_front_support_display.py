"""Switch only our newly-added runs to clearer camera/colors, preserve v1 files."""
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store
from backend.sessions import import_session

ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'artifacts/front-support-quality-20261101'
CAP=Path('/home/hyeon/HandStand/logs/joint20_step_quality_20261101')
def main():
    reg=json.loads((ART/'REGISTERED.json').read_text());store=Store();results=[]
    for kind,item in reg['registered'].items():
        run=store.run(item['run_id']);assert run['policy_id']==item['policy_id']
        (ART/(kind+'_V1_RUN.json')).write_text(json.dumps(run,ensure_ascii=False))
        root=Path(item['session']);manifest=root/'session.json';shutil.copy2(manifest,root/'session_v1.json')
        doc=json.loads(manifest.read_text());media=[];index=json.loads((CAP/kind/'videos_v2/INDEX.json').read_text())
        for record in index['records']:
            v=record['media']
            if not v:continue
            filename=f'case{record["case"]:02d}_clear_1x.mp4';shutil.copy2(CAP/kind/'videos_v2'/v['path'],root/filename)
            media.append({**v,'path':filename,'env':'0','episode':str(record['case'])})
        doc['media']=media;manifest.write_text(json.dumps(doc,ensure_ascii=False,indent=2))
        updated=import_session(store,root);wanted={m['path'] for m in media}
        updated['media']=[m for m in updated['media'] if m['path'] in wanted]
        updated['metadata']['artifacts']=run['metadata'].get('artifacts',[])
        updated['metadata']['display_note']='동일 기록의 카메라·표시색만 조정해7cm단과발이보이도록했습니다.기존v1영상/문서는보존했습니다.'
        store.save_run(updated);results.append(dict(kind=kind,run_id=run['id'],videos=len(updated['media'])))
    (ART/'DISPLAY_VERIFIED.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print(results)
if __name__=='__main__':main()
