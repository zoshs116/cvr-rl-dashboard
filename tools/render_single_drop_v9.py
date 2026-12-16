"""Match the archived7895 white-map, leg colors, inset and VP9 capture style."""
from pathlib import Path
from xml.etree import ElementTree as ET
import sys,json,copy
import numpy as np
import cv2
import imageio.v2 as imageio
ROOT=Path(__file__).resolve().parents[1];RESEARCH=Path('/home/hyeon/HandStand')
sys.path.insert(0,str(RESEARCH/'scripts/analysis'))
from record_go2_9cm_success import load_renderer
from run_go2_A_three_landing_hypotheses import sha

OUT=ROOT/'data/captures/single-drop-v9-20261028'
def main():
    plan=json.loads((OUT/'PLAN.json').read_text());original=Path(plan['scene']);sourcehash=sha(original)
    tree=ET.parse(original);reference=RESEARCH/'logs/9cm_stepwise_white_20261016/white_map_v2/stairs_9cm_white.xml';white=ET.parse(reference)
    for asset in tree.findall('asset'):
        for item in list(asset):
            if item.tag=='texture' or item.get('name')=='stair_material':asset.remove(item)
    destination=tree.find('asset')
    for name in ['studio_sky','studio_floor','concrete','step_nosing']:
        item=next(item for asset in white.findall('asset') for item in asset if item.get('name')==name)
        destination.append(copy.deepcopy(item))
    # A single unbounded lower floor needs contrast against the white sky;
    # this is display material only, never the model stepped by the controller.
    next(item for item in destination if item.get('name')=='studio_floor').set('rgba','.82 .87 .92 1')
    for world in tree.findall('worldbody'):
        for geom in world.findall('geom'):
            if geom.get('name')=='final_floor':geom.set('material','studio_floor')
            elif geom.get('name')=='upper_tread':geom.set('material','concrete')
    world=tree.findall('worldbody')[-1]
    ET.SubElement(world,'geom',name='visual_nosing_0',type='box',pos='.496 0 .0003',size='.004 .75 .00025',contype='0',conaffinity='0',group='2',mass='0',material='step_nosing')
    scene=OUT/'single_drop_white_display.xml';tree.write(scene,encoding='utf-8',xml_declaration=True)
    renderer=load_renderer(OUT,scene_path=scene);renderer.highlight_front_legs()
    opts=dict(codec='libvpx-vp9',ffmpeg_params=['-crf','24','-b:v','0','-deadline','realtime','-cpu-used','6'],macro_block_size=None)
    records=[]
    for slug in ('success','failure'):
        folder=OUT/slug;result=json.loads((folder/'RESULT.json').read_text());events=result['events']
        with np.load(folder/'rollout.npz') as z:mechanical=z['mechanical'][:,0];s=z['states'][:,0]
        times=s[:,40]-s[0,40];start=max(0,events['first_contact']-40)
        end=events['recovery']+25 if slug=='success' else events['posture_loss']+20
        indices=np.arange(start,end+1);assert end<len(times)
        normal=folder/'single_drop_1x.webm';slow=folder/'single_drop_05x.webm';assert not normal.exists() and not slow.exists()
        def status(k):
            if events['posture_loss'] is not None and k>=events['posture_loss']:return 'Posture loss confirmed; no bilateral lower support'
            if events['recovery'] is not None and k>=events['recovery']+25:return 'Sequential descent + recovery retained for0.5s'
            if events['recovery'] is not None and k>=events['recovery']:return '400ms recovery confirmed on the lower flat floor'
            if events['pair'] is not None and k>=events['pair']:return 'Both front feet support the lower flat floor'
            if events['opposite_lift'] is not None and k>=events['opposite_lift']:return 'FR lower support; FL lifts and follows'
            if events['first_lower'] is not None and k>=events['first_lower']:
                fl_upper=s[k,32]<.485 and abs(s[k,34]-.022)<.025 and s[k,41]>=.1*s[k,39]
                return 'FR reaches down; FL remains on upper support' if fl_upper else 'FR lower contact; FL has not reached the lower floor'
            return 'Approach to one7cm drop onto a flat lower floor'
        with imageio.get_writer(normal,fps=50,**opts) as writer,imageio.get_writer(slow,fps=25,**opts) as slow_writer:
            for j,k in enumerate(indices):
                picture=renderer.frame(mechanical[k])[::-1].copy();top=renderer.frame(mechanical[k],True)[::-1].copy();picture[110:312,908:1268]=cv2.resize(top,(360,202))
                cv2.rectangle(picture,(907,109),(1268,312),(185,196,207),1)
                for half,out in ((False,writer),(True,slow_writer)):
                    pic=picture.copy();cv2.rectangle(pic,(0,0),(1280,102),(246,248,250),-1);cv2.rectangle(pic,(0,670),(1280,720),(246,248,250),-1)
                    title=f'7 cm | ONE DROP + FLAT FLOOR | final PPO120 | '+('0.5x slow motion' if half else '1x real time')
                    for text,y in ((title,34),(status(k),77)):
                        cv2.putText(pic,text,(20,y),cv2.FONT_HERSHEY_SIMPLEX,.66,(28,40,52),2,cv2.LINE_AA)
                    foot=f'Orange: FL | Blue: FR | Actual MuJoCo states | t={times[k]:.2f}s | '+('success case44' if slug=='success' else 'failure case13')
                    cv2.putText(pic,foot,(20,703),cv2.FONT_HERSHEY_SIMPLEX,.59,(28,40,52),1,cv2.LINE_AA);out.append_data(pic)
                    if not half and (j in [0,len(indices)//2,len(indices)-1] or k in [v for v in events.values() if v is not None]):imageio.imwrite(folder/f'frame_{k:04d}.png',pic)
                if j%100==0:print('RENDER',slug,j,'/',len(indices),flush=True)
        mappings=[]
        for file,fps,rate in [(normal,50,1),(slow,25,.5)]:
            mappings.append({'path':file.name,'fps':fps,'playback_rate':rate,'duration':len(indices)/fps,'start_time':float(times[start]),'frame_times':times[indices].tolist(),'source_steps':indices.tolist(),'source':'MuJoCo','label':'실시간 · 1배속' if rate==1 else '느리게 · 0.5배속','width':1280,'height':720,'alignment':'same_fresh_rollout_frame_times'})
        (folder/'VIDEO.json').write_text(json.dumps(mappings,ensure_ascii=False,indent=2));records.append({'slug':slug,'frames':len(indices),'source_start_s':float(times[start]),'source_end_s':float(times[end]),'style_source':str(RESEARCH/'scripts/analysis/record_go2_9cm_proper_case76.py')});print('VIDEO',records[-1],flush=True)
    assert sha(original)==sourcehash
    (OUT/'RENDER_RESULT.json').write_text(json.dumps({'source_scene_sha':sourcehash,'display_scene':str(scene),'display_changes_only':['white background/materials','noncolliding step-edge marker','FL orange FR blue','same7895 camera and overhead inset'],'videos':records},indent=2))
if __name__=='__main__':main()
