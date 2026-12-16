"""Publish two archived Isaac trials; display-only MuJoCo replay, no rollout."""
from pathlib import Path
from xml.etree import ElementTree as ET
import argparse
import ctypes
import importlib.util
import json
import shutil
import sqlite3
import struct
import subprocess
import sys
import sysconfig
import time

import numpy as np

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.core import Store,digest,dumps,uid
from backend.display_assets import assimp,dae_bounds
from backend.identity import execution_identity
from backend.sessions import import_session
from backend.figures import create_figure,list_figures
from backend.workspace_tree import get_workspace,apply_action

PROJECT=Path('/home/hyeon/Go2Parkour')
REF=PROJECT/'experiments/corner_benchmark_20261111'
SOURCE=REF/'quad_test_clean'
OUT=ROOT/'data/studies/agility-wtw39-38-20261113'
ROBOT=PROJECT/'assets/robots/go2_handstand_common_v1/source'
PID=uid('agility-wtw39-38-20261113')
TITLE='사족보행 · L자 코너 39cm / 38cm'


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(dumps(value))


def prepare():
    OUT.mkdir(parents=True,exist_ok=True)
    report=json.loads((SOURCE/'RESULT.json').read_text());assert report['complete']and report['frozen_weights_exact']
    choices=[next(c for c in report['cases']if c['width']==w and c['map']=='corner'and c['success']==ok)for w,ok in [(.39,True),(.38,False)]]
    ids=[c['case']for c in choices];raw={}
    with np.load(SOURCE/'traces.npz')as z:
        for key in ['t','active','root','q','qvel','wall','command','desired','action','torque','requested_torque','support','world_low','world_high']:
            raw[key]=z[key][:,ids].copy()
    source_sha=digest(SOURCE/'traces.npz')
    for j,case in enumerate(choices):
        folder=OUT/('width39'if j==0 else 'width38');folder.mkdir(exist_ok=True)
        start=case['gate_s']-1.;event=case['finish_s']if case['success']else case['first_contact']['time_s']
        end=event+(1. if case['success']else 2.)
        selected=(raw['t'][:,j]>=start)&(raw['t'][:,j]<=end)
        data={k:v[selected,j]for k,v in raw.items()}
        assert len(data['t'])>100 and np.all(np.diff(data['t'])>0)
        np.savez_compressed(folder/'SAMPLES.npz',**data)
        write(folder/'CASE.json',dict(**case,source_trace=str(SOURCE/'traces.npz'),source_sha256=source_sha,
              selection='first qualifying original evaluation case; clip from 1s before entry gate to 1s after success / 2s after contact',
              source_start_s=float(data['t'][0]),source_end_s=float(data['t'][-1]),original_simulator='Isaac Lab',
              recorded_rate_hz=10,no_new_physics=True,post_verdict='original zero-command continuation, not a new attempt'))
    write(OUT/'PLAN.json',dict(source_result=str(SOURCE/'RESULT.json'),source_sha256=digest(SOURCE/'RESULT.json'),
         source_trace_sha256=source_sha,case_ids=ids,new_pages=1,new_policy_versions=0,
         renderer='MuJoCo display-only from original recorded state, 10Hz; no integration/interpolation',
         folder='핸드스탠드 agility',criteria=report['physical'],training_updates=0,hardware_commands=0))
    print('PREPARED',ids,flush=True)


def stl(source,target):
    lib=assimp();props=lib.aiCreatePropertyStore();scene=None
    try:
        lib.aiSetImportPropertyInteger(props,b'IMPORT_COLLADA_IGNORE_UP_DIRECTION',1)
        scene=lib.aiImportFileExWithProperties(str(source).encode(),0x8|0x100,None,props)
        if not scene:raise ValueError('cannot read display mesh')
        if lib.aiExportScene(scene,b'stlb',str(target).encode(),0)!=0:raise ValueError('cannot export display mesh')
    finally:
        if scene:lib.aiReleaseImport(scene)
        lib.aiReleasePropertyStore(props)
    data=target.read_bytes();n=struct.unpack_from('<I',data,80)[0]
    records=np.frombuffer(data,offset=84,count=n,dtype=np.dtype([('normal','<f4',(3,)),('v','<f4',(3,3)),('attr','<u2')]))
    vertices=records['v'].reshape(-1,3);bounds=np.array([vertices.min(0),vertices.max(0)])
    expected,triangles=dae_bounds(source)
    assert triangles==n and np.allclose(bounds,expected,atol=1e-5,rtol=1e-5)
    return dict(source=str(source),sha256=digest(source),triangles=n,max_bounds_delta=float(abs(bounds-expected).max()))


def make_scene(width):
    folder=OUT/'render';meshes=folder/'meshes';meshes.mkdir(parents=True,exist_ok=True)
    tree=ET.parse(REF/f'native_w{round(width*100)}.xml');root=tree.getroot()
    asset=ET.SubElement(root,'asset');conversions=[]
    urdf=ET.parse(ROBOT/'go2_description_original.urdf')
    for geom in root.findall('.//body/geom'):geom.set('group','3')
    bodies={b.get('name'):b for b in root.findall('.//body')}
    for link in urdf.findall('link'):
        for index,visual in enumerate(link.findall('visual')):
            mesh=visual.find('geometry/mesh')
            if mesh is None:continue
            source=ROBOT/mesh.get('filename').split('package://go2_description/',1)[1]
            target=meshes/(source.stem+'.stl')
            if not target.exists():conversions.append(stl(source,target))
            name='display_'+source.stem
            if not any(x.get('name')==name for x in asset):ET.SubElement(asset,'mesh',name=name,file=str(target))
            origin=visual.find('origin');xyz=origin.get('xyz','0 0 0')if origin is not None else '0 0 0'
            angles=origin.get('rpy','0 0 0')if origin is not None else '0 0 0'
            color='.12 .16 .20 1'if any(x in link.get('name')for x in ['calf','foot'])else '.65 .69 .74 1'
            ET.SubElement(bodies[link.get('name')],'geom',name=f'display_{link.get("name")}_{index}',type='mesh',mesh=name,
                          pos=xyz,euler=angles,contype='0',conaffinity='0',group='2',rgba=color)
    world=root.find('worldbody')
    for geom in world.findall('geom'):
        geom.set('rgba','.69 .74 .80 .22'if geom.get('type')=='box'else '.91 .94 .96 1')
    ET.SubElement(world,'light',pos='-1 -1 4',dir='.2 .2 -1',directional='true')
    visual=ET.SubElement(root,'visual');ET.SubElement(visual,'global',offwidth='1280',offheight='720')
    ET.SubElement(visual,'headlight',ambient='.25 .25 .25',diffuse='.65 .65 .65')
    # Every wall remains full height; only its display opacity changes.
    path=folder/f'corner_{round(width*100)}.xml';tree.write(path,encoding='utf-8',xml_declaration=True)
    if conversions:write(folder/'MESH_VALIDATION.json',conversions)
    return path


def render():
    import imageio.v2 as imageio
    from PIL import Image,ImageDraw,ImageFont
    folder=OUT/'render';folder.mkdir(exist_ok=True)
    original=Path('/home/hyeon/HandStand/scripts/analysis/go2_replay_renderer.cpp')
    code=original.read_text().replace('camera.lookat[0]=overhead?.95:.80;camera.lookat[1]=0.;camera.lookat[2]=overhead?0.:.35;',
          'camera.lookat[0]=-.30;camera.lookat[1]=.35;camera.lookat[2]=.10;')
    code=code.replace('camera.distance=overhead?2.6:2.9;camera.azimuth=overhead?-90.:-115.;camera.elevation=overhead?-89.:-20.;',
          'camera.distance=2.55;camera.azimuth=-115.;camera.elevation=-64.;')
    cpp=folder/'renderer.cpp';cpp.write_text(code);binary=folder/'go2_replay_renderer.so'
    mj=Path('/home/hyeon/unitree_mujoco/simulate/mujoco')
    subprocess.run(['g++','-O2','-std=c++17','-shared','-fPIC',str(cpp),'-o',str(binary),'-I'+str(mj/'include'),
        '-I'+sysconfig.get_paths()['include'],'-I/home/hyeon/miniconda3/envs/env_isaaclab/lib/python3.11/site-packages/torch/include',
        '-L'+str(mj/'lib'),'-lmujoco','-lEGL','-Wl,-rpath,'+str(mj/'lib')],check=True)
    spec=importlib.util.spec_from_file_location('go2_replay_renderer',binary);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    report=json.loads((SOURCE/'RESULT.json').read_text());sdk=[f'{leg}_{j}_joint'for leg in ['FR','FL','RR','RL']for j in ['hip','thigh','calf']]
    indices=[report['joint_names'].index(name)for name in sdk]
    for name in ['width39','width38']:
        dest=OUT/name;case=json.loads((dest/'CASE.json').read_text())
        if (dest/'VIDEO.json').exists()and json.loads((dest/'VIDEO.json').read_text()).get('style_version')==2:continue
        with np.load(dest/'SAMPLES.npz')as z:raw={k:z[k]for k in z.files}
        scene=make_scene(case['width']);renderer=module.Renderer(str(scene),1280,720)
        mechanical=np.zeros((len(raw['t']),64));mechanical[:,:7]=raw['root'][:,:7];mechanical[:,13:25]=raw['q'][:,indices]
        path=dest/'mujoco.mp4';event=case['finish_s']if case['success']else case['first_contact']['time_s']
        with imageio.get_writer(path,fps=10,codec='libx264',quality=8,macro_block_size=None,ffmpeg_params=['-preset','fast','-threads','2','-movflags','+faststart'])as movie:
            for k,state in enumerate(mechanical):
                picture=renderer.frame(state)[::-1].copy()
                canvas=Image.fromarray(picture);draw=ImageDraw.Draw(canvas)
                draw.rectangle((0,0,1280,95),fill=(246,248,250));draw.rectangle((0,663,1280,720),fill=(246,248,250))
                verdict=('39cm | SUCCESS: whole body cleared the L-corner'if case['success']else '38cm | WALL CONTACT: RR thigh, not a fall label')
                stage='original continuation after verdict'if raw['t'][k]>event else 'original recorded approach / corner traversal'
                for text,y,size in [(verdict,32,.68),('Isaac trial replayed in MuJoCo | recorded 10 Hz | full-height transparent walls',70,.53),
                    (f'Case {case["case"]} | source t={raw["t"][k]:.2f}s | {stage}',698,.58)]:
                    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',round(size*32))
                    draw.text((20,y-20),text,font=font,fill=(28,40,52))
                picture=np.asarray(canvas)
                movie.append_data(picture)
                if k in [0,len(raw['t'])//2,len(raw['t'])-1]:imageio.imwrite(dest/f'frame-{k:04d}.jpg',picture)
                if k%100==0:print('RENDER',name,k,len(raw['t']),flush=True)
        del renderer
        write(dest/'VIDEO.json',dict(path='mujoco.mp4',source='MuJoCo',fps=10,width=1280,height=720,duration=len(raw['t'])/10,
             start_time=float(raw['t'][0]),playback_rate=1,frame_times=raw['t'],source_steps=np.arange(len(raw['t'])),
             renderer='MuJoCo display only; source simulation Isaac Lab; no new physics or interpolation',
             source_trace_sha256=case['source_sha256'],video_sha256=digest(path),style_version=2))
        print('RENDER_DONE',name,flush=True)


def register():
    import csv
    store=Store();before=get_workspace(store)
    if not (OUT/'CATALOG_BEFORE.sqlite3').exists():
        with store.connect()as c:
            b=sqlite3.connect(OUT/'CATALOG_BEFORE.sqlite3');c.backup(b);b.close()
        write(OUT/'WORKSPACE_BEFORE.json',before)
    reference=json.loads((SOURCE/'RESULT.json').read_text());pins=json.loads((REF/'INPUTS.json').read_text())['sha256']
    component_names=[name for name in pins if any(x in name for x in ['wtw_go2_adapter','corridor_alignment_controller_v4','body_latest.jit','adaptation_module_latest.jit','parameters.json','unitree_go1.pt'])]
    for name in component_names:assert digest(PROJECT/name)==pins[name]
    body=next(PROJECT/name for name in component_names if name.endswith('body_latest.jit'))
    policy=dict(id=PID,root=str(OUT),name=TITLE,kind='policy',algorithm='WTW 사족보행 + PI·기하 경로',control_dt=.02,
         description='동일 사족보행 기준선의 39cm 코너 완주와 38cm 벽 접촉 사례입니다. 당시 Isaac 실행의 저장된 자세를 MuJoCo로 재생했습니다.',
         model_source=store.register_file(PID,body),execution_stack=[dict(name=name,sha256=pins[name])for name in component_names],
         runtime_contract={'physics_dt':.005,'control_dt':.02,'saved_trace_dt':.1,'source_simulator':'Isaac Lab','display_renderer':'MuJoCo'},
         config={},inputs=[],outputs=[],observation_specs=[],reward_specs=[],files=[],created_at=time.time(),
         system_overview={'title':'사족보행 · 협소 L자 코너','note':'공개 WTW 가중치 + PI·알려진 지형 경로. 선택 영상은 대표 사례이며, 전체 100회 평가는 39cm 27/100, 38cm 0/100입니다. 사족보행 전체의 물리적 한계를 뜻하지 않습니다.','items':[]})
    store.save_policy(policy)
    session=OUT/'session';(session/'robot').mkdir(parents=True,exist_ok=True)
    shutil.copy2(ROBOT/'go2_description_original.urdf',session/'robot/go2.urdf');shutil.copytree(ROBOT/'dae',session/'robot/dae',dirs_exist_ok=True)
    specs={};media=[];events=[];labels={};scenes={};contexts={};assessments=[]
    with (session/'trace.csv').open('w',newline='')as stream:
        writer=None
        for episode,name in enumerate(['width39','width38']):
            folder=OUT/name;case=json.loads((folder/'CASE.json').read_text())
            with np.load(folder/'SAMPLES.npz')as z:a={k:z[k]for k in z.files}
            t=a['t'];columns={};n=len(t)
            def add(field,values,label,unit='',category='몸 상태',**extra):
                columns[field]=values;specs[field]=dict(display_name=label,unit=unit,category=category,provenance='recorded_sim_state',**extra)
            add('time_s',t,'원 실행 시각','s','시간')
            for j,axis in enumerate('xyz'):
                add('base/'+axis,a['root'][:,j],'몸통 위치 '+axis,'m',frame_id='world')
                add('base/v'+axis,a['root'][:,7+j],'몸통 속도 '+axis,'m/s',frame_id='world')
                add('base/w'+axis,a['root'][:,10+j],'몸통 각속도 '+axis,'rad/s',frame_id='world')
            for j,(axis,label,unit)in enumerate([('vx','앞뒤 속도','m/s'),('vy','좌우 속도','m/s'),('wz','회전 속도','rad/s')]):
                add('command/'+axis,a['command'][:,j],'보정 후 보행 명령 · '+label,unit,'명령')
                add('desired/'+axis,a['desired'][:,j],'경로 추종 목표 · '+label,unit,'명령')
            for j,axis in enumerate('xyzw'):add('base/q'+axis,a['root'][:,[4,5,6,3][j]],'몸통 회전 '+axis)
            for j,joint in enumerate(reference['joint_names']):
                for quantity,value,unit in [('position',a['q'][:,j],'rad'),('velocity',a['qvel'][:,j],'rad/s'),
                       ('target',a['action'][:,j],'rad'),('error',a['action'][:,j]-a['q'][:,j],'rad'),('torque',a['torque'][:,j],'N·m')]:
                    add(f'joint/{joint}/{quantity}',value,joint+' · '+quantity,unit,'관절',joint=joint,quantity=quantity,
                        description='원 실행의 제어 구간 종료 표본입니다. 토크는 시뮬 적용 effort이며 실물 센서값이 아닙니다.')
            add('contact/wall_peak',a['wall'].max(axis=(1,2)),'벽 접촉력 · 직전 20ms 최대','N','접촉',
                description='5ms 판정의 20ms 최대를 100ms마다 저장했습니다. 저장되지 않은 사이 시각의 힘은 보간하지 않습니다.')
            add('task/support',a['support'].astype(float),'원 평가 자세·지지 조건','bool','과제')
            add('task/post_verdict',1-a['active'].astype(float),'판정 이후 원 기록','bool','과제')
            if writer is None:writer=csv.writer(stream);writer.writerow(['env_id','episode_id','step',*columns]);schema=list(columns)
            assert list(columns)==schema
            writer.writerows([0,episode,k,*[float(value[k])for value in columns.values()]]for k in range(n))
            label='39cm · L자 코너 완주'if case['success']else '38cm · 오른쪽 뒤 허벅지 벽 접촉'
            key=f'0|{episode}';labels[key]=label
            native=ET.parse(REF/f'native_w{round(case["width"]*100)}.xml')
            boxes=[]
            for g in native.find('worldbody').findall('geom'):
                if g.get('type')=='plane':boxes.append(dict(name='floor',center=[0,0,-.025],half_size=[5,5,.025],color=[225,233,240]))
                elif g.get('type')=='box':boxes.append(dict(name=g.get('name'),center=list(map(float,g.get('pos').split())),half_size=list(map(float,g.get('size').split())),color=[145,160,178,65]))
            scenes[key]=boxes;clip=json.loads((folder/'VIDEO.json').read_text());shutil.copy2(folder/'mujoco.mp4',session/f'{episode}.mp4')
            media.append({**clip,'path':f'{episode}.mp4','env':'0','episode':str(episode),'label':label})
            note=('코너 전체를 빠져나가 원 기준을 충족한 사례입니다.'if case['success']else
                  f'벽 무접촉 기준 초과입니다. 최초 {case["first_contact"]["time_s"]:.3f}초에 오른쪽 뒤 허벅지에서 {case["first_contact"]["force_N"]:.2f}N을 검출했습니다(실패 기준 >1N). 낙상 실패로 표시하지 않습니다.')
            contexts[key]=dict(context=label,analysis_window_s=[float(t[0]),float(t[-1])],paired_playback={'start_time_s':float(t[0]),'end_time_s':float(t[-1])},
                display_note=note+' 당시 Isaac Lab 실행을 저장한 10Hz 표본의 MuJoCo 재생입니다. 판정 뒤 구간도 원 기록이며 새로운 시도가 아닙니다.',
                conditions={'terrain':'L자 코너','corridor_width_cm':case['width']*100,'wall_height_m':1.5,'source_simulator':'Isaac Lab','saved_rate_hz':10})
            events.append(dict(env='0',episode=str(episode),step=int(np.argmin(abs(t-(case['finish_s']if case['success']else case['first_contact']['time_s'])))),
                               label='코너 완주'if case['success']else '오른쪽 뒤 허벅지 벽 접촉 >1N',origin='original_frozen_evaluation'))
            assessments.append(dict(episode=str(episode),label=label,**case))
    robot=dict(urdf='robot/go2.urdf',packages={'go2_description':'.'},label='공통 Go2 · 실제 저장 자세',
        joints=[{'name':j,**{q:f'joint/{j}/{q}'for q in ['position','velocity','target','torque','error']}}for j in reference['joint_names']],
        base_pose={'position':['base/x','base/y','base/z'],'quaternion_xyzw':['base/qx','base/qy','base/qz','base/qw']},scene_boxes=scenes['0|0'],scene_boxes_by_episode=scenes)
    metadata=dict(name='WTW 사족보행 · 39cm / 38cm',simulator='MuJoCo',episode_labels=labels,scene_contexts=contexts,
        scene_assessments=assessments,context='동일 WTW+PI+기하 경로 · 원 Isaac 실행 기록',time_alignment='recorded_step',
        state_timing='10Hz 원 기록 표본. 제어주기 20ms, 물리주기 5ms. 관절목표·적용 effort는 표시 시각 직전 제어구간입니다.',
        missing=['카메라·라이다 센서 원본','정책 내부 관측 벡터','실물 로봇 측정값'],paired_playback=contexts['0|0']['paired_playback'])
    doc=dict(schema_version=1,policy_id=PID,model_sha256=policy['model_source']['sha256'],execution_identity=execution_identity(policy),
             trace='trace.csv',signal_specs=specs,metadata=metadata,robot=robot,media=media,events=events)
    write(session/'session.json',doc);run=import_session(store,session)
    for e in run['episodes']:e['label']=labels[f'{e["env"]}|{e["episode"]}']
    store.save_run(run)
    if not list_figures(store,PID):
        create_figure(store,PID,dict(kind='success_rate',title='WTW 사족보행 · L자 코너 폭별 완주율',
             condition='같은 초기 편차 100회씩 · 39cm / 38cm',success_definition='모든 5ms 시점에서 벽 힘 >1N 없이 몸 전체 출구 통과·방향 10도 이내·0.2초 유지.',
             caption='선택한 영상 2개와 전체 평가 분모를 구분합니다. 이 정책·제어 설정의 결과이며 사족보행 전체의 물리적 한계가 아닙니다.',
             source_note=str(SOURCE/'RESULT.json'),groups=[{'label':'39cm','successes':27,'trials':100},{'label':'38cm','successes':0,'trials':100}]),[PROJECT,OUT])
    folder=next(n for n in get_workspace(store)['nodes']if n['kind']=='folder'and n['name']=='핸드스탠드 agility')
    page='policy-'+PID;apply_action(store,dict(op='move',id=page,parent_id=folder['id']))
    with store.connect()as c:
        tree=json.loads(c.execute('SELECT document FROM workspace_tree WHERE id=1').fetchone()[0]);node=next(n for n in tree['nodes']if n['id']==page)
        node['target']={'policy_id':PID,'view':'signals','run_id':run['id'],'env':'0','episode':'0','step':0,
                        'state':{'replayOpen':True,'mediaSource':'MuJoCo','analysis':{'custom':['base/vx','base/wz','contact/wall_peak'],'smoothing':0,'columns':'2'}}}
        tree['revision']+=1;c.execute('UPDATE workspace_tree SET document=? WHERE id=1',(dumps(tree),))
    old={n['id']:n for n in before['nodes']};after={n['id']:n for n in get_workspace(store)['nodes']}
    assert all(after[k]==v for k,v in old.items())
    write(OUT/'REGISTERED.json',dict(policy_id=PID,page_id=page,run_id=run['id'],folder_id=folder['id'],episodes=run['episodes'],
         new_pages=1,new_policy_versions=0,url=f'http://127.0.0.1:8765/?policy={PID}&page={page}&view=signals'))
    print((OUT/'REGISTERED.json').read_text(),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['prepare','render','register']);args=p.parse_args()
    {'prepare':prepare,'render':render,'register':register}[args.phase]()
