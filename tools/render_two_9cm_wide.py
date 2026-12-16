"""Separate MuJoCo videos from the exact evaluated poses; no reintegration."""
from pathlib import Path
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

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/studies/two-9cm-wide-20261113'
RESEARCH=Path('/home/hyeon/HandStand')
sys.path.insert(0,str(ROOT/'tools'))
from evaluate_handstand_versions import write,sha

def make_renderer():
    source=RESEARCH/'scripts/analysis/go2_replay_renderer.cpp';code=source.read_text()
    code=code.replace('camera.lookat[0]=overhead?.95:.80;',
        'camera.lookat[0]=overhead?1.1:std::clamp(x(0)+.25,.8,4.5);')
    code=code.replace('camera.distance=overhead?2.6:2.9;','camera.distance=overhead?4.1:3.55;')
    cpp=OUT/'video_renderer.cpp';cpp.write_text(code);binary=OUT/'go2_replay_renderer.so'
    mujoco=Path('/home/hyeon/unitree_mujoco/simulate/mujoco')
    command=['g++','-O2','-std=c++17','-shared','-fPIC',str(cpp),'-o',str(binary),
        '-I'+str(mujoco/'include'),'-I'+sysconfig.get_paths()['include'],
        '-I/home/hyeon/miniconda3/envs/env_isaaclab/lib/python3.11/site-packages/torch/include',
        '-L'+str(mujoco/'lib'),'-lmujoco','-lEGL','-Wl,-rpath,'+str(mujoco/'lib')]
    subprocess.run(command,check=True)
    write(OUT/'RENDER_BUILD.json',dict(command=command,original_source_sha256=sha(source),private_source_sha256=sha(cpp),
        display_only=True,changes=['camera distance and follow lookat; no physics']))
    tree=ET.parse(OUT/'map/scene.xml');root=tree.getroot()
    reference=ET.parse(RESEARCH/'logs/9cm_stepwise_white_20261016/white_map_v2/stairs_9cm_white.xml')
    for visual in list(root.findall('visual')):root.remove(visual)
    root.append(copy.deepcopy(reference.find('visual')))
    for world in root.findall('worldbody'):
        for light in list(world.findall('light')):world.remove(light)
    ET.SubElement(root.findall('worldbody')[-1],'light',pos='1 0 2.5',dir='0 0 -1',directional='true')
    asset=root.find('asset')
    for item in list(asset):
        if item.tag=='texture' or item.get('name')in ['stair_material','studio_sky','studio_floor','concrete','step_nosing']:asset.remove(item)
    for name in ['studio_sky','studio_floor','concrete','step_nosing']:
        asset.append(copy.deepcopy(next(i for a in reference.findall('asset')for i in a if i.get('name')==name)))
    next(i for i in asset if i.get('name')=='studio_floor').set('rgba','.82 .87 .92 1')
    for world in root.findall('worldbody'):
        for geom in world.findall('geom'):
            if geom.get('name')=='final_floor':geom.set('material','studio_floor')
            elif geom.get('name')in ['upper_tread','stair_1']:geom.set('material','concrete')
    for i,x,z in [(0,.496,.0003),(1,1.296,-.0897)]:
        ET.SubElement(root.findall('worldbody')[-1],'geom',name=f'display_edge_{i}',type='box',pos=f'{x} 0 {z}',size='.004 1.5 .00025',
            contype='0',conaffinity='0',mass='0',group='2',material='step_nosing')
    scene=OUT/'display.xml';tree.write(scene,encoding='utf-8',xml_declaration=True)
    spec=importlib.util.spec_from_file_location('go2_replay_renderer',binary);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module,scene

def extract(row,version):
    folder=Path(row['source_folder']);i=row['case'];runtime=json.loads((folder/'RUNTIME.json').read_text())
    with np.load(folder/'TRACE.npz')as z:
        if version=='ppo120':m=z['mechanical'][:,i].copy()
        else:
            q=z['qpos'][:,i].copy();v=z['qvel'][:,i].copy();m=np.zeros((len(q),64));m[:,:7]=q[:,:7]
            m[:,13:25]=q[:,runtime['qpos_addresses']];m[:,25:37]=v[:,runtime['qvel_addresses']]
            m[:,52:64]=z['target'][:,i]
    return m

def main():
    summary=json.loads((OUT/'SUMMARY.json').read_text());assert all(v['n']==128 for v in summary['versions'].values())
    module,scene=make_renderer();records=[]
    for version,doc in summary['versions'].items():
        success=next((r for r in doc['rows']if r['retained_to_horizon']),None)
        if success is None:
            best=next((r for r in doc['rows']if r['two_levels_continuous']),None)
            if best is None:best=next((r for r in doc['rows']if r['second_level_both_ordered']),doc['rows'][0])
            primary=('attempt',best)
        else:primary=('success',success)
        candidates=[r for r in doc['rows']if r['two_levels_continuous']and not r['final_plus_two_seconds']]
        if not candidates:candidates=[r for r in doc['rows']if not r['final_plus_two_seconds']]
        selections=[primary]
        alternate=next((r for r in candidates if r['case_id']!=primary[1]['case_id']),None)
        if alternate is not None:selections.append(('failure',alternate))
        for name,row in selections:
            folder=OUT/'videos'/f'{version}_{name}';folder.mkdir(parents=True,exist_ok=True)
            if (folder/'VIDEO.json').exists():
                records.append(json.loads((folder/'VIDEO.json').read_text()));continue
            m=extract(row,version);times=3+np.arange(len(m))*.02
            write(folder/'CASE.json',dict(**row,selection='first qualifying case in declared evaluation order',selected_example_not_success_rate=True))
            np.savez_compressed(folder/'POSE.npz',mechanical=m,times=times)
            renderer=module.Renderer(str(scene),1280,720);renderer.highlight_front_legs()
            outcome='SUCCESS: BOTH 9cm DROPS + FINAL SUPPORT VERIFIED' if name=='success'else name.upper()+': '+row['reason'].replace('_',' ')
            video=folder/'mujoco.mp4'
            eventsteps={int(np.argmin(abs(times-t)))for t in row['first_foot_support_times_s']+row['second_ordered_foot_support_times_s']+[row['retention_confirmed_time_s']]if t is not None}
            with imageio.get_writer(video,fps=50,codec='libx264',quality=8,macro_block_size=None,
                ffmpeg_params=['-movflags','+faststart','-preset','fast','-threads','2'])as writer:
                for k,state in enumerate(m):
                    picture=renderer.frame(state)[::-1].copy();top=renderer.frame(state,True)[::-1].copy()
                    picture[110:312,908:1268]=cv2.resize(top,(360,202));cv2.rectangle(picture,(907,109),(1268,312),(185,196,207),1)
                    cv2.rectangle(picture,(0,0),(1280,102),(246,248,250),-1);cv2.rectangle(picture,(0,670),(1280,720),(246,248,250),-1)
                    for text,y in [(f'{version} | TWO 9cm DROPS | 80cm TREAD / 3m WIDTH | 1x',34),(outcome,77),
                        (f'FL orange / FR blue | selected {name} case {row["case_id"]} | physical t={times[k]:.2f}s | same evaluated state',703)]:
                        cv2.putText(picture,text,(20,y),cv2.FONT_HERSHEY_SIMPLEX,.61,(28,40,52),1,cv2.LINE_AA)
                    writer.append_data(picture)
                    if k in eventsteps or k in [0,500,750,1000,len(m)-1]:imageio.imwrite(folder/f'frame-{k:04d}.jpg',picture)
                    if k%300==0:print('RENDER_TWO',version,name,k,flush=True)
            del renderer
            meta=dict(path=str(video),frames=len(m),fps=50,duration=len(m)/50,frame_times=times,source_steps=np.arange(len(m)),
                selected_case_id=row['case_id'],source_trace_sha256=sha(Path(row['source_folder'])/'TRACE.npz'),video_sha256=sha(video),
                source_start_s=3.,source_end_s=float(times[-1]),no_truncation=True,no_physics_reintegration=True)
            write(folder/'VIDEO.json',meta);records.append(meta);print('VIDEO_DONE',folder,flush=True)
    write(OUT/'VIDEOS.json',records)

if __name__=='__main__':main()
