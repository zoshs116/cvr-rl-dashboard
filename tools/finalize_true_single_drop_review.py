"""Attach final floor-load and real-GUI audit without adding more examples."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store

ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'artifacts/true-single-drop-review-20261101'
R=Path('/home/hyeon/HandStand/logs/true_single_drop_review_20261101')


def main():
    reg=json.loads((ART/'RESULT.json').read_text());final=json.loads((R/'FINAL_REVIEW.json').read_text());store=Store()
    assert final['summary']==reg['summary']
    for item in reg['runs']:
        run=store.run(item['run_id']);docpath=Path(run['session_root'])/'session.json';doc=json.loads(docpath.read_text())
        (ART/f'{item["label"]}_SESSION_BEFORE_FINAL.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2))
        metadata=doc['metadata'];metadata['floor_load_audit']='실제 바닥 반력만 분리해도 모든 주요256개 판정이 동일. 저장 명령 재실행의 물리 상태 오차0.'
        metadata['slip_sensitivity']={'speed_mps':[.05,.10,.15],'passes_of256':[0,13,42],'duration_s':.06,'loaded_foot_BW':.25,
            'warning':'.10에서5.1%,.15에서16.4%로 달라집니다. 검증용 운영 정의이며 사람 눈의 유일한 성공 정답이 아닙니다.'}
        metadata['actual_standard_GUI_check']='같은 맵·입력·전체정책으로 수동GUI1회에서 순차지지와900ms회복+3초지지 확인. 지속미끄럼 진단도 검출됨. 이것으로 GUI성공률을 추정하지 않습니다.'
        metadata['outcome_scope']+=' 바닥 하중 분리 재검증까지 완료했습니다. 미끄럼 속도 문턱.10→.15에서 전체 통과13→42/256으로 달라져5.1%를 유일한 시각적 성공률로 해석하면 안 됩니다.'
        docpath.write_text(json.dumps(doc,ensure_ascii=False,indent=2));run['metadata']=metadata
        for path,label in [(R/'FINAL_REVIEW.json','최종 조건·256회·미끄럼 문턱 민감도'),(R/'STANDARD_GUI_ACTUAL_TRIAL.json','실제표준MuJoCo/DDS1회 별도확인')]:
            f=store.register_file(reg['policy_id'],path);run['metadata'].setdefault('artifacts',[]).append({'label':label,'file_id':f['id']})
        store.save_run(run)
    assert len(store.runs(reg['policy_id']))==2
    (ART/'FINALIZED.json').write_text(json.dumps({'counts_match_floor_verified_final':True,'only_two_examples':True,'url':reg['url']},indent=2))
    print(reg['url'],flush=True)


if __name__=='__main__':main()
