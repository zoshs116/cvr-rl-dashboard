"""Additional explicitly flagged case, without replacing the ordered32 sample."""
import csv,json,shutil,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,DATA
from backend.identity import execution_identity
from backend.sessions import import_session
from backend.workspace_tree import apply_action

ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'artifacts/front-support-quality-20261101';CAP=Path('/home/hyeon/HandStand/logs/joint20_step_quality_20261101')
def main():
    store=Store();reg=json.loads((ART/'REGISTERED.json').read_text());item=reg['registered']['joint20'];policy=store.policy(item['policy_id']);parent=store.run(item['run_id'])
    folder=CAP/'joint20';index=json.loads((folder/'videos_flag50/INDEX.json').read_text())['records'][0];v=index['media'];case=50
    root=DATA/'sessions/front-support-quality-joint20-flag50-20261101';root.mkdir(exist_ok=False)
    shutil.copytree(Path(item['session'])/'robot',root/'robot')
    shutil.copy2(folder/'videos_flag50'/v['path'],root/v['path'])
    z=np.load(folder/'CAPTURE.npz');first,last=index['source_start_step'],index['source_end_step'];steps=np.arange(first,last+1)
    s,m=z['states'][steps,case],z['mechanical'][steps,case];kin=np.load(folder/'KINEMATICS.npz')['case050'][steps]
    cols={};specs={}
    def add(key,value,label,unit='',**kw):cols[key]=value;specs[key]=dict(display_name=label,unit=unit,**kw)
    add('time_s',s[:,40],'실제 물리 시각','s')
    for j,ax in enumerate('xyz'):add('base/'+ax,m[:,j],'몸체 위치 '+ax,'m',frame_id='world');add('base/v'+ax,m[:,7+j],'몸체 속도 '+ax,'m/s',frame_id='world');add('base/w'+ax,m[:,10+j],'몸체 각속도 '+ax,'rad/s',frame_id='world')
    for j,ax in enumerate('xyzw'):add('base/q'+ax,m[:,[4,5,6,3][j]],'몸체 quaternion '+ax)
    joints=[f'{leg}_{part}_joint' for leg in ['FR','FL','RR','RL'] for part in ['hip','thigh','calf']]
    for j,name in enumerate(joints):
        for q,x,u in [('position',m[:,13+j],'rad'),('velocity',m[:,25+j],'rad/s'),('target',m[:,52+j],'rad'),('error',m[:,52+j]-m[:,13+j],'rad')]:add('joint/'+name+'/'+q,x,name+' · '+q,u,joint=name,quantity=q)
    add('quality/gx',s[:,10],'핸드스탠드 자세 축');add('quality/yaw_deg',np.rad2deg(s[:,7]),'방향 오차','deg');add('quality/rear_BW',s[:,30:32].sum(1)/s[:,39],'뒷발 하중 합','BW')
    for foot,leg in enumerate(['FL','FR']):
        add('load/'+leg+'_BW',s[:,41+foot]/s[:,39],leg+' 체중 대비 실제 하중','BW')
        add('contact/'+leg+'_tangent_diagnostic',kin[:,foot*10+6],leg+' 접촉점 접선속도(20ms 진단)','m/s',provenance='offline_recorded_pose_kinematics')
    with (root/'trace.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['env_id','episode_id','step',*cols]);w.writerows([0,case,int(k),*[float(vals[j]) for vals in cols.values()]] for j,k in enumerate(steps))
    result=json.loads((folder/'RESULT.json').read_text())['rows'][case]
    doc=dict(schema_version=1,policy_id=policy['id'],model_sha256=policy['model_source']['sha256'],execution_identity=execution_identity(policy),trace='trace.csv',signal_specs=specs,
        robot={'urdf':'robot/go2.urdf','packages':{'go2_description':'.'},'label':'같은128 평가 · 추가접촉진단',
            'joints':[{'name':j,**{q:f'joint/{j}/{q}' for q in ['position','velocity','target','error']}} for j in joints],
            'base_pose':{'position':['base/x','base/y','base/z'],'quaternion_xyzw':['base/qx','base/qy','base/qz','base/qw']},'scene_boxes':parent['robot']['scene_boxes']},
        media=[{**v,'env':'0','episode':'50'}],events=[],metadata=dict(name='추가 진단 · case50 접촉 이동 경고(회복은 성공)',
            context='전체128 중 앞발지지회복104개를 검사하다 접촉점속도>.1m/s가60ms지속된유일한사례를추가했습니다.순서고정32개와별도인진단입니다.',
            display_note='case50은81% 회복 성공에 포함되지만,방향품질은미충족이고하중중접촉이동경고가있습니다.즉81%를무미끄럼·완전한방향회복성공률로부르면안됩니다.',
            outcome_scope='기존성공라벨을바꾸지않고예외를공개합니다.접촉이동거리는20ms기구학근사이며정확한2ms미끄럼거리가아닙니다.',
            conditions={'height_cm':7,'landing_depth_cm':40,'friction':.4,'offset':12950000,'case':50,'actual_lead':'FL'},
            outcome=result,default_step=int(first),time_alignment='recorded_step',
            missing=['이사례547입력','이사례교정활성원기록','실제구동토크','실물센서','Isaac영상']))
    (root/'session.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2));run=import_session(store,root)
    targetpage=reg['pages'][0]['page_id']
    with store.connect() as c:tree=json.loads(c.execute('select document from workspace_tree where id=1').fetchone()[0])
    parent_id=next(n['parent_id'] for n in tree['nodes'] if n['id']==targetpage)
    t=apply_action(store,dict(op='add_page',name='추가 진단 · case50 접촉 이동',parent_id=parent_id,
        target={'policy_id':policy['id'],'view':'signals','run_id':run['id'],'env':'0','episode':'50','step':int(first),'state':{'replayOpen':True}}))
    out=dict(run_id=run['id'],policy_id=policy['id'],page_id=t['last_created_id'],case=50,not_in_ordered32=True)
    (ART/'FLAG50_REGISTERED.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(out)
if __name__=='__main__':main()
