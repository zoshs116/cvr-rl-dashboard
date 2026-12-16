"""Provision real-data figures and a stopped Go2 profile, no robot connection."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import ROOT,Store
from backend.figures import create_figure,list_figures
from backend.live import LiveManager
s=Store();pid='8d619640cc193b9110cb';p=s.policy(pid);manager=LiveManager(s);existing=manager.configs(pid)
profile=next((v for v in existing if v['label']=='Go2 · ROS2 상태 수신'),None)
if not profile:profile=manager.save({'policy_id':pid,'reference_run_id':p['preferred_run_id'],'label':'Go2 · ROS2 상태 수신','topics':{'lowstate':'/lowstate','joint_states':'','imu':'','odom':'','image':'','points':'','tf':'','policy':''},'mapping_confirmed':False})
runs=json.loads((ROOT/'artifacts/v11-final-recordings.json').read_text())['runs'];specs=[]
curves=[]
for r in runs:
 for leg in ['FR','FL']:
  curves.append({'run_id':r['run_id'],'field':'contact/'+leg,'label':('성공' if r['slug']=='success' else '낙상')+' · '+('오른쪽 앞발' if leg=='FR' else '왼쪽 앞발'),'anchor_step':r['events']['first_contact']})
specs.append({'kind':'signals','title':'7cm 단차 하강 · 성공과 낙상의 앞발 접촉','caption':'각 한 번의 선택 실행입니다. 최초 하부 접촉을 0초로 맞춰 전후 힘 변화를 비교합니다. 전체 성공률을 뜻하지 않습니다.','condition':'같은 최종 PPO120 · 7cm 단차 하나와 하부 평지 · 실행 seed는 다름','source_note':'원래 수집된 시뮬 접촉력 원본 값 · 평활/재실행 없이 표시 · 성공/낙상 각각 선택 사례1개','curves':curves})
specs.append({'kind':'signals','title':'연결 PPO120 · 학습 중 평균 보상','caption':'연결 보정의 실제120업데이트 기록입니다. 조건부 학습 rollout 집계이며 전체 시작 평가 성공률이 아닙니다.','condition':'최종 연결 보정 학습 기록 · Learner update 축','source_note':'등록된 실제 training.jsonl의 reward_mean · 원본 값','curves':[{'run_id':'f88b66be4865efca407d','env':'learner','field':'reward_mean','label':'학습 rollout 평균 보상'}]})
figures=[]
for spec in specs:
 current=next((f for f in list_figures(s,pid) if f['title']==spec['title']),None)
 figures.append(current or create_figure(s,pid,spec,[s.root]))
folder=ROOT/'data/figure_specs';folder.mkdir(exist_ok=True)
for i,spec in enumerate(specs):(folder/f'v17-{i+1}.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2))
report={'source':profile,'figures':[{'id':f['id'],'title':f['title']} for f in figures],'robot_connected':False,'source_started':False};(ROOT/'artifacts/v17-provisioned.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False))
