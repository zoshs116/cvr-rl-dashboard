"""One continuous representative MuJoCo movie per verified outcome."""
from pathlib import Path
import sys,json,argparse,importlib.util
import numpy as np
import cv2
import imageio.v2 as imageio
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/captures/single-drop-v11-20261028';OLD=ROOT/'data/captures/single-drop-v9-20261028'
def main():
 p=argparse.ArgumentParser();p.add_argument('--slug',required=True);args=p.parse_args();folder=OUT/args.slug;r=json.loads((folder/'RESULT.json').read_text());ev=r['events']
 assert r['sequential'] and r['stable_2s'] if args.slug=='success' else ev['fall'] is not None
 spec=importlib.util.spec_from_file_location('go2_replay_renderer',OLD/'go2_replay_renderer.so');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 renderer=module.Renderer(str(OLD/'single_drop_white_display.xml'),1280,720);renderer.highlight_front_legs()
 with np.load(folder/'rollout.npz') as z:m=z['mechanical'][:,0];s=z['states'][:,0]
 first,last=r['window_steps'];indices=np.arange(first,last+1);times=s[:,40]-s[0,40];video=folder/'single_drop_full_1x.webm';assert not video.exists()
 opts=dict(codec='libvpx-vp9',ffmpeg_params=['-crf','24','-b:v','0','-deadline','realtime','-cpu-used','6'],macro_block_size=None)
 def status(k):
  if ev['fall'] is not None and k>=ev['fall']:return 'Actual fall confirmed after lower-floor landing'
  if ev.get('stable_2s') is not None and k>=ev['stable_2s']:return 'Two seconds of lower-floor balance verified; continued motion'
  if ev['pair'] is not None and k>=ev['pair']:return 'Both front feet on lower floor; balance follow-through'
  if ev['opposite_lift'] is not None and k>=ev['opposite_lift']:return 'FR supports below; FL lifts and follows'
  if ev['first_lower'] is not None and k>=ev['first_lower']:return 'First front foot supports the lower floor'
  return 'Approach in handstand; one 7 cm drop onto flat floor'
 preview_indices=set(np.linspace(first,last,24,dtype=int).tolist())|{v for v in ev.values() if v is not None and first<=v<=last};thumbs=[]
 with imageio.get_writer(video,fps=50,**opts) as writer:
  for j,k in enumerate(indices):
   picture=renderer.frame(m[k])[::-1].copy();top=renderer.frame(m[k],True)[::-1].copy();picture[110:312,908:1268]=cv2.resize(top,(360,202));cv2.rectangle(picture,(907,109),(1268,312),(185,196,207),1)
   cv2.rectangle(picture,(0,0),(1280,102),(246,248,250),-1);cv2.rectangle(picture,(0,670),(1280,720),(246,248,250),-1)
   for line,y in [(f'7 cm | ONE DROP + FLAT FLOOR | final PPO120 | {args.slug.upper()} | 1x',34),(status(k),77)]:cv2.putText(picture,line,(20,y),cv2.FONT_HERSHEY_SIMPLEX,.66,(28,40,52),2,cv2.LINE_AA)
   cv2.putText(picture,f'FL orange / FR blue | actual states | source t={times[k]:.2f}s | step {k}',(20,703),cv2.FONT_HERSHEY_SIMPLEX,.59,(28,40,52),1,cv2.LINE_AA);writer.append_data(picture)
   if k in preview_indices:imageio.imwrite(folder/f'frame_{k:04d}.png',picture)
   if k in set(np.linspace(first,last,24,dtype=int)):thumbs.append(cv2.resize(picture,(400,225)))
   if j%100==0:print('RENDER',args.slug,j,len(indices),flush=True)
 cv2.imwrite(str(ROOT/f'artifacts/v11-{args.slug}-full-sheet.jpg'),np.vstack([np.hstack(thumbs[i:i+4]) for i in range(0,24,4)]))
 media={'path':video.name,'fps':50,'playback_rate':1,'duration':len(indices)/50,'start_time':float(times[first]),'frame_times':times[indices].tolist(),'source_steps':indices.tolist(),'source':'MuJoCo','label':'성공 · 순차 하강과 안정 유지' if args.slug=='success' else '실패 · 착지 후 실제 낙상','width':1280,'height':720,'alignment':'same_fresh_rollout_frame_times'}
 (folder/'VIDEO.json').write_text(json.dumps([media],ensure_ascii=False,indent=2));print('VIDEO',json.dumps({k:v for k,v in media.items() if k not in ['frame_times','source_steps']}),flush=True)
if __name__=='__main__':main()
