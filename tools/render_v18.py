"""Official MuJoCo display-only rendering of the exact fresh recorded states."""
from pathlib import Path
import sys,json,subprocess,sysconfig,importlib.util,xml.etree.ElementTree as ET
import numpy as np
import imageio.v2 as imageio
import cv2
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/v54-flat-v18';folder=OUT/'flat32'
source=Path('/home/hyeon/HandStand/scripts/analysis/go2_replay_renderer.cpp')
code=source.read_text().replace('camera.lookat[0]=overhead?.95:.80;camera.lookat[1]=0.;camera.lookat[2]=overhead?0.:.35;','camera.lookat[0]=-.12;camera.lookat[1]=-.025;camera.lookat[2]=overhead?0.:.30;').replace('camera.distance=overhead?2.6:2.9;','camera.distance=overhead?2.0:2.1;')
target=OUT/'go2_replay_renderer.cpp';target.write_text(code);binary=OUT/'go2_replay_renderer.so';mujoco=Path('/home/hyeon/unitree_mujoco/simulate/mujoco')
cmd=['g++','-O2','-std=c++17','-shared','-fPIC',str(target),'-o',str(binary),'-I'+str(mujoco/'include'),'-I'+sysconfig.get_paths()['include'],'-I/home/hyeon/miniconda3/envs/env_isaaclab/lib/python3.11/site-packages/torch/include','-L'+str(mujoco/'lib'),'-lmujoco','-lEGL','-Wl,-rpath,'+str(mujoco/'lib')];subprocess.run(cmd,check=True)
spec=importlib.util.spec_from_file_location('go2_replay_renderer',binary);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
scene=ET.parse(OUT/'scene/scene.xml');assets=ET.SubElement(scene.getroot(),'asset');ET.SubElement(assets,'texture',name='display_checker',type='2d',builtin='checker',rgb1='.80 .84 .89',rgb2='.93 .95 .98',width='512',height='512');ET.SubElement(assets,'material',name='display_ground',texture='display_checker',texuniform='true',texrepeat='2 2',reflectance='0');scene.find('./worldbody/geom').set('material','display_ground');scene.find('./worldbody/geom').set('rgba','1 1 1 1');scene.write(OUT/'scene/render_scene.xml',encoding='utf-8',xml_declaration=True)
renderer=mod.Renderer(str(OUT/'scene/render_scene.xml'),1280,720);renderer.highlight_front_legs()
with np.load(folder/'rollout.npz') as z:m=z['mechanical'].copy();times=z['time_s'].copy()
path=folder/'mujoco_grid.webm';assert not path.exists()
with imageio.get_writer(path,fps=50,codec='libvpx-vp9',macro_block_size=None,ffmpeg_params=['-crf','28','-b:v','0','-deadline','realtime','-cpu-used','6','-threads','4']) as writer:
 for i,state in enumerate(m):
  t=times[i];label='FORWARD' if 8<=t<13 else 'BACKWARD' if 13<=t<18 else 'LEFT YAW' if 18<=t<22 else 'RIGHT YAW' if 22<=t<26 else 'ENTRY / HOLD' if t<8 else 'STOP / REANCHOR'
  frame=renderer.frame(state)[::-1].copy();top=cv2.resize(renderer.frame(state,True)[::-1].copy(),(320,180));frame[96:276,944:1264]=top
  cv2.rectangle(frame,(0,0),(1280,80),(238,243,249),-1);cv2.putText(frame,f'V5.4 / model19098 | Flat ground | {label} | t={t:.2f}s | 1x',(20,32),cv2.FONT_HERSHEY_SIMPLEX,.7,(33,52,76),2,cv2.LINE_AA)
  cv2.putText(frame,'Fresh MuJoCo rollout. External hold uses SIM ORACLE POSE, not Point-LIO.',(20,64),cv2.FONT_HERSHEY_SIMPLEX,.59,(60,82,106),1,cv2.LINE_AA)
  cv2.rectangle(frame,(0,682),(1280,720),(238,243,249),-1);cv2.putText(frame,'FR = blue / FL = orange | Recorded signals and 3D share the same source frames.',(20,706),cv2.FONT_HERSHEY_SIMPLEX,.57,(60,82,106),1,cv2.LINE_AA)
  writer.append_data(frame)
  if i in [0,250,550,800,1000,1200,1500]:imageio.imwrite(folder/f'preview-{i:04d}.png',frame)
  if i%300==0:print('RENDER',i,'/',len(m),flush=True)
video={'path':path.name,'source':'MuJoCo','label':'평지 · 기립·전후진·좌우 회전 · 새 시뮬','env':'0','episode':'0','fps':50,'duration':len(times)/50,'start_time':float(times[0]),'frame_times':times.tolist(),'playback_rate':1,'alignment':'exact_fresh_rollout_states','method':'official mjv/mjr renderer on separate display mjData; fixed world camera and display-only checker texture; no physics integration'}
(folder/'VIDEO.json').write_text(json.dumps(video,ensure_ascii=False,indent=2));print(path,flush=True)
