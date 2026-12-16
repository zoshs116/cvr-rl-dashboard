"""Render the just-captured rollout, with exact frame-to-source timestamps."""
from pathlib import Path
import sys,json
import numpy as np
import imageio.v2 as imageio
import cv2
ROOT=Path(__file__).resolve().parents[1];RESEARCH=Path('/home/hyeon/HandStand')
sys.path.insert(0,str(RESEARCH/'scripts/analysis'))
from record_go2_9cm_success import load_renderer

def main():
    full='--full' in sys.argv
    out=ROOT/'data/captures/final120-20261028';plan=json.loads((out/'PLAN.json').read_text())
    renderer=load_renderer(out,scene_path=plan['scene'])
    for case in (2,1):
        folder=out/f'case{case}';result=json.loads((folder/'RESULT.json').read_text())
        with np.load(folder/'rollout.npz') as a:
            state=a['states'][:,0];mechanical=a['mechanical'][:,0]
        times=state[:,40]-state[0,40];indices=np.arange(len(times)) if full else np.flatnonzero((times>=7.5-1e-8)&(times<=13.5+1e-8))
        path=folder/('mujoco_full.mp4' if full else 'mujoco.mp4');assert not path.exists()
        with imageio.get_writer(path,fps=50,codec='libx264',quality=8,macro_block_size=None) as writer:
            for j,i in enumerate(indices):
                picture=renderer.frame(mechanical[i])[::-1].copy()
                cv2.rectangle(picture,(0,0),(1280,82),(27,43,62),-1)
                cv2.putText(picture,f'Final connected PPO120 | 7cm / 36cm | case {case} | t={times[i]:.2f}s',(22,32),cv2.FONT_HERSHEY_SIMPLEX,.72,(244,247,250),2,cv2.LINE_AA)
                status='FIRST TREAD RESULT: recovery + departure verified' if case==2 else 'FIRST TREAD RESULT: strict bilateral support not achieved'
                cv2.putText(picture,status,(22,65),cv2.FONT_HERSHEY_SIMPLEX,.65,(197,223,216) if case==2 else (183,210,248),1,cv2.LINE_AA)
                writer.append_data(picture)
                if j==len(indices)//2:imageio.imwrite(folder/('preview_full.png' if full else 'preview.png'),picture)
                if j%100==0:print('RENDER',case,j,'/',len(indices),flush=True)
        mapping={'file':path.name,'source':'MuJoCo','fps':50,'duration':len(indices)/50,'start_time':float(times[indices[0]]),
                 'frame_times':times[indices].tolist(),'source_steps':indices.tolist(),'width':1280,'height':720,
                 'method':'official MuJoCo scene/render APIs on a separate display mjData, using states from the fresh rollout; no new physics integration'}
        (folder/('VIDEO_FULL.json' if full else 'VIDEO.json')).write_text(json.dumps(mapping,indent=2));print('SAVED',path,flush=True)
if __name__=='__main__':main()
