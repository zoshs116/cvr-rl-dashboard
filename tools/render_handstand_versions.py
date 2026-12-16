"""Record official MuJoCo display-only video from the newly evaluated states."""
from pathlib import Path
import argparse
import copy
import importlib.util
import json
import subprocess
import sys
import sysconfig
from xml.etree import ElementTree as ET

import cv2
import imageio.v2 as imageio
import numpy as np
import yaml

ROOT=Path(__file__).resolve().parents[1]
STUDY=ROOT/'data/studies/handstand-versions-20261113'
RESEARCH=Path('/home/hyeon/HandStand')
sys.path.insert(0,str(ROOT/'tools'))
from evaluate_handstand_versions import sha,write

def choose(version,cm):
    pool=[]
    for offset in [83713000,83714000]:
        folder=STUDY/'evaluation'/f'{version}_{cm:02d}_{offset}'
        if not (folder/'COMPLETED.json').exists():raise RuntimeError(f'Not finished: {folder}')
        result=json.loads((folder/'RESULT.json').read_text())
        pool += [(folder,r) for r in result['rows']]
    success=[v for v in pool if v[1]['metrics']['settled_functional_then2s'] and not v[1]['metrics']['full_horizon_fall']]
    failure=[v for v in pool if not v[1]['metrics']['settled_functional_then2s'] and v[1]['metrics']['full_horizon_fall'] and v[1]['entry'] is not None]
    # Prefer a failed landing where both feet reached the lower floor. If the
    # old system has none, name it explicitly as failure after first contact.
    paired=[v for v in failure if v[1]['pair'] is not None]
    if paired:failure=paired
    if not success or not failure:raise RuntimeError(f'No qualifying success/fall example: {version} {cm}')
    return [('success',*success[0]),('failure',*failure[0])]

def display_scene(version,cm,out):
    if version=='ppo120':
        tree=ET.parse(RESEARCH/'logs/true_single_drop_review_20261101/map/scene.xml')
    else:
        archive=RESEARCH/'artifacts/go2_handstand_v54_stair_reference_model7895_2026-10-06/mujoco/robot'
        tree=ET.parse(archive/'go2.xml');root=tree.getroot();root.find('compiler').set('meshdir',str(archive/'assets'))
        world=root.find('worldbody')
        ET.SubElement(world,'geom',name='lower_floor',type='plane',pos=f'0 0 {-cm/100}',size='0 0 .05',friction='.4 .02 .01')
        ET.SubElement(world,'geom',name='upper_tread',type='box',pos='-1.75 0 -.10',size='2.25 .75 .10',friction='.4 .02 .01')
    reference=ET.parse(RESEARCH/'logs/9cm_stepwise_white_20261016/white_map_v2/stairs_9cm_white.xml')
    for item in list(tree.getroot()):
        if item.tag=='visual':tree.getroot().remove(item)
    tree.getroot().append(copy.deepcopy(reference.find('visual')))
    for world in tree.findall('worldbody'):
        for light in list(world.findall('light')):world.remove(light)
    ET.SubElement(tree.findall('worldbody')[-1],'light',pos='.8 0 2.5',dir='0 0 -1',directional='true')
    asset=tree.find('asset')
    for x in list(asset):
        if x.tag=='texture' or x.get('name') in ['stair_material','studio_sky','studio_floor','concrete','step_nosing']:asset.remove(x)
    for name in ['studio_sky','studio_floor','concrete','step_nosing']:
        item=next(i for a in reference.findall('asset') for i in a if i.get('name')==name)
        asset.append(copy.deepcopy(item))
    next(x for x in asset if x.get('name')=='studio_floor').set('rgba','.82 .87 .92 1')
    for world in tree.findall('worldbody'):
        for geom in world.findall('geom'):
            if geom.get('name') in ['final_floor','lower_floor']:geom.set('material','studio_floor')
            if geom.get('name')=='upper_tread':geom.set('material','concrete')
    ET.SubElement(tree.findall('worldbody')[-1],'geom',name='display_edge',type='box',pos='.496 0 .0003',size='.004 .75 .00025',contype='0',conaffinity='0',group='2',mass='0',material='step_nosing')
    scene=out/'display.xml';tree.write(scene,encoding='utf-8',xml_declaration=True)
    return scene

def renderer(scene,out):
    source=RESEARCH/'scripts/analysis/go2_replay_renderer.cpp'
    binary=STUDY/'go2_replay_renderer.so'
    if not binary.exists():
        mujoco=Path('/home/hyeon/unitree_mujoco/simulate/mujoco')
        command=['g++','-O2','-std=c++17','-shared','-fPIC',str(source),'-o',str(binary),
                 '-I'+str(mujoco/'include'),'-I'+sysconfig.get_paths()['include'],
                 '-I/home/hyeon/miniconda3/envs/env_isaaclab/lib/python3.11/site-packages/torch/include',
                 '-L'+str(mujoco/'lib'),'-lmujoco','-lEGL','-Wl,-rpath,'+str(mujoco/'lib')]
        subprocess.run(command,check=True)
        write(STUDY/'RENDER_BUILD.json',dict(command=command,source_sha256=sha(source)))
    if 'go2_replay_renderer' not in sys.modules:
        spec=importlib.util.spec_from_file_location('go2_replay_renderer',binary)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);sys.modules['go2_replay_renderer']=module
    module=sys.modules['go2_replay_renderer']
    r=module.Renderer(str(scene),1280,720);r.highlight_front_legs();return r

def extract(version,folder,case):
    i=case['case'];runtime=json.loads((folder/'RUNTIME.json').read_text())
    with np.load(folder/'TRAJECTORY.npz') as z:
        high=z['high'][i].copy();obs=z['obs'][:,i].copy();action=z['action'][:,i].copy()
        pose=z['input_pose'][:,i].copy();n=len(obs)
        if version=='ppo120':
            m=z['mechanical'][:,i].copy();grid=z['grid_world'][:,i].copy();reference=z['grid_reference'][:,i].copy()
        else:
            q=z['qpos'][:,i];v=z['qvel'][:,i]
            m=np.zeros((n,64));m[:,:7]=q[:,:7];m[:,13:25]=q[:,runtime['qpos_addresses']]
            m[:,25:37]=v[:,runtime['qvel_addresses']];m[1:,7:13]=high.reshape(-1,10,96)[:,-1,5:11]
            m[:,52:64]=z['target'][:,i]
            p=pose[:,:3];quat=pose[:,3:7];quat=quat/np.linalg.norm(quat,axis=1,keepdims=True)
            w,x,y,zz=quat.T
            lateral=np.c_[2*(x*y-w*zz),1-2*(x*x+zz*zz)];lateral/=np.maximum(np.linalg.norm(lateral,axis=1,keepdims=True),1e-9)
            forward=np.c_[lateral[:,1],-lateral[:,0]]
            lx=np.repeat(np.arange(21,dtype=np.float32)*np.float32(.05)-np.float32(.25),13)
            ly=np.tile(np.arange(13,dtype=np.float32)*np.float32(.05)-np.float32(.30),21)
            xy=p[:,None,:2]+lx[None,:,None]*forward[:,None,:]+ly[None,:,None]*lateral[:,None,:]
            cfg=yaml.safe_load(Path(runtime['parent_config']).read_text())
            params=cfg['observations']['mujoco_fixed_stair_height_grid']['params']
            levels=np.where(xy[:,:,0]<float(params['edge_distance']),0,
                np.clip(np.floor((xy[:,:,0]-float(params['edge_distance']))/float(params['tread_depth']))+1,1,int(params['num_steps'])))
            geometry=-case['height_m']*levels;reference=geometry.max(1)
            grid=np.concatenate((xy,(reference[:,None]+obs[:,235:508]/5)[...,None],obs[:,235:508,None]),axis=2)
            expected=(geometry-reference[:,None])*5
            assert np.max(abs(expected-obs[:,235:508]))<2e-6,'Analytic grid does not match actual policy input'
        assert n==1101 and len(high)==11000
        result=dict(mechanical=m,obs=obs,action=action,input_pose=pose,grid_world=grid,
                    grid_reference=reference,high=high,time_s=3+np.arange(n)*.02)
        if version=='source250':result['residual_obs']=z['residual_obs'][:,i].copy()
        return result

def run(version,cm):
    for outcome,folder,case in choose(version,cm):
        out=STUDY/'scenes'/f'{version}_{cm:02d}_{outcome}'
        if (out/'COMPLETED.json').exists() and json.loads((out/'COMPLETED.json').read_text()).get('style_version')==2:continue
        out.mkdir(parents=True,exist_ok=True)
        data=extract(version,folder,case);np.savez_compressed(out/'SAMPLES.npz',**data)
        label='SUCCESS: sequential descent + recovery + 2s support' if outcome=='success' else 'FAILURE: lower contact followed by physical fall'
        write(out/'CASE.json',dict(version=version,cm=cm,outcome=outcome,source_folder=str(folder),
            trajectory_sha256=sha(folder/'TRAJECTORY.npz'),assessment=case,
            selection='First qualifying case in two predeclared groups; success without full-horizon fall, failure after lower contact. Prefer bilateral lower contact for failure.',
            selected_example_not_success_rate=True))
        scene=display_scene(version,cm,out);r=renderer(scene,out)
        path=out/'mujoco.mp4';times=data['time_s'];m=data['mechanical']
        with imageio.get_writer(path,fps=50,codec='libx264',quality=8,macro_block_size=None,
            ffmpeg_params=['-movflags','+faststart','-preset','fast','-threads','2']) as writer:
            for k in range(len(m)):
                picture=r.frame(m[k])[::-1].copy();top=r.frame(m[k],True)[::-1].copy()
                picture[110:312,908:1268]=cv2.resize(top,(360,202))
                cv2.rectangle(picture,(907,109),(1268,312),(185,196,207),1)
                cv2.rectangle(picture,(0,0),(1280,102),(246,248,250),-1)
                cv2.rectangle(picture,(0,670),(1280,720),(246,248,250),-1)
                for text,y in [(f'{version} | {cm} cm | ONE DROP + FLAT FLOOR | 1x',34),(label,77),
                    (f'Orange: FL | Blue: FR | Actual evaluated states | physical t={times[k]:.2f}s | case {case["case_id"]}',703)]:
                    cv2.putText(picture,text,(20,y),cv2.FONT_HERSHEY_SIMPLEX,.62,(28,40,52),1,cv2.LINE_AA)
                writer.append_data(picture)
                if k in [0,450,550,650,800,1100]:imageio.imwrite(out/f'frame-{k:04d}.jpg',picture)
                if k%250==0:print('RENDER',out.name,k,flush=True)
        del r
        write(out/'VIDEO.json',dict(path=path.name,source='MuJoCo',label=f'{cm}cm · '+('성공' if outcome=='success' else '실패'),
            fps=50,width=1280,height=720,duration=len(m)/50,playback_rate=1,start_time=3.,
            frame_times=times,source_steps=np.arange(len(m)),alignment='same_evaluation_state_full_horizon'))
        write(out/'COMPLETED.json',dict(frames=len(m),source_start_s=3.,source_end_s=25.,
            no_physics_reintegration=True,no_clipping=True,style_version=2,video_sha256=sha(path)))
        print('RENDER_DONE',out.name,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--version',required=True);p.add_argument('--cm',type=int,required=True);a=p.parse_args();run(a.version,a.cm)
