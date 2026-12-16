"""Render five successful, recorded trajectories; no physics replay or training."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sysconfig
import cv2
import imageio.v2 as imageio
import numpy as np
from native_height_showcase_prepare import OUT, ROOT, sha, write


def main():
    manifest=json.loads((OUT/'RESULTS.json').read_text())
    dest=OUT/'videos';dest.mkdir(exist_ok=True)
    if (dest/'INDEX.json').exists():
        old=json.loads((dest/'INDEX.json').read_text())
        assert all(sha(dest/e['media']['path'])==e['video_sha'] for e in old['entries'])
        print('REUSE_RENDER',dest,flush=True);return
    source=ROOT/'scripts/analysis/go2_motion_review_renderer.cpp'
    binary=dest/'go2_replay_renderer.so'
    mj=Path('/home/hyeon/unitree_mujoco/simulate/mujoco')
    if not binary.exists():
        cmd=['g++','-O2','-std=c++17','-shared','-fPIC',str(source),'-o',str(binary),
            '-I'+str(mj/'include'),'-I'+sysconfig.get_paths()['include'],
            '-I/home/hyeon/miniconda3/envs/env_isaaclab/lib/python3.11/site-packages/torch/include',
            '-L'+str(mj/'lib'),'-lmujoco','-lEGL','-Wl,-rpath,'+str(mj/'lib')]
        subprocess.run(cmd,check=True)
        write(dest/'BUILD.json',dict(command=cmd,source_sha=sha(source),
            base_renderer_sha=sha(ROOT/'scripts/analysis/go2_replay_renderer.cpp'),physics_never_stepped=True))
    spec=importlib.util.spec_from_file_location('go2_replay_renderer',binary)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    entries=[];sheet=np.full((5*200,7*300,3),248,np.uint8)
    for ri,r in enumerate(manifest['heights']):
        cm=r['height_cm'];case=r['video_case'];row=r['row']
        with np.load(Path(r['source_result']).parent/'CAPTURE.npz') as z:
            s=z['states'][:,case].copy();m=z['mechanical'][:,case].copy()
        key=f'{cm/100:.9f}'.replace('.','p')
        meta=json.loads((ROOT/'logs/shared_height_curriculum_20261103/maps'/key/'META.json').read_text())
        renderer=module.Renderer(meta['scene'],960,640);renderer.highlight_front_legs()
        assert row['whole_horizon_break'] is None and not row['metrics']['full_horizon_fall']
        flight=[(p.get('episode_flight') or {}).get('start') for p in row['paths']]
        flight=[t for t in flight if t is not None]
        start=max(float(s[0,40]),(min(flight) if flight else row['entry'])-.6)
        first=int(np.argmin(abs(s[:,40]-start)));last=len(s)-1
        ids=list(range(first,last+1))
        def frame(k):
            pic=renderer.frame(m[k],False,1)[::-1].copy()
            cv2.rectangle(pic,(0,0),(960,71),(250,251,252),-1)
            cv2.putText(pic,f'{cm} cm | Native {r["model"]} | successful example c{case} | 0.5x',
                (12,27),cv2.FONT_HERSHEY_SIMPLEX,.62,(25,40,60),1,cv2.LINE_AA)
            cv2.putText(pic,f'Physical t={s[k,40]:.2f}s | FL/FR floor {s[k,41]:.0f}/{s[k,42]:.0f}N | observed through25s',
                (12,54),cv2.FONT_HERSHEY_SIMPLEX,.53,(25,40,60),1,cv2.LINE_AA)
            return pic
        video=dest/f'{cm}cm.mp4'
        assert not video.exists(),f'Preserve partial video for inspection: {video}'
        with imageio.get_writer(video,fps=25,codec='libx264',macro_block_size=None,
                ffmpeg_params=['-crf','19','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart']) as writer:
            for k in ids:writer.append_data(frame(k))
        stamps=[row['entry']-.15,row['entry'],row['pair'],row['pair']+.4,
            row['settled_complete_time'],row['settled_complete_time']+2,25.]
        for ci,t in enumerate(stamps):
            k=int(abs(s[:,40]-t).argmin())
            sheet[ri*200:(ri+1)*200,ci*300:(ci+1)*300]=cv2.resize(frame(k),(300,200))
        media=dict(path=video.name,label=f'{cm}cm · {r["model"]} · 순차 하강·회복 성공 예시',
            env='0',episode=str(cm),fps=25,duration=len(ids)/25,start_time=float(s[first,40]),
            playback_rate=.5,frame_times=[float(s[k,40]) for k in ids],source_steps=ids,time_mapping='source_seconds')
        entries.append(dict(height_cm=cm,model=r['model'],case=case,category=r['video_category'],
            source_result=r['source_result'],source_result_sha=r['source_result_sha'],
            capture_sha=sha(Path(r['source_result']).parent/'CAPTURE.npz'),scene=meta['scene'],scene_sha=meta['scene_sha'],
            first_step=first,last_step=last,media=media,video_sha=sha(video),row=row))
        print('RENDERED',cm,case,r['video_category'],len(ids),flush=True)
        del renderer
    imageio.imwrite(dest/'overview.jpg',sheet,quality=96)
    write(dest/'INDEX.json',dict(entries=entries,selection_plan=str(OUT/'PLAN.json'),
        no_re_simulation=True,no_interpolation=True,not_population_rate=True,
        original_physics_and_model_unchanged=True,physical_end_s=25.,playback_speed=.5))


if __name__=='__main__':main()
