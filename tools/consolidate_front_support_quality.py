"""One compiled video + synchronized trace; preserve all original trial files."""
import csv,json,shutil,subprocess,sys
from pathlib import Path
import imageio_ffmpeg
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,DATA
from backend.identity import execution_identity
from backend.sessions import import_session
from backend.workspace_tree import apply_action

ROOT=Path(__file__).resolve().parents[1];ART=ROOT/'artifacts/front-support-quality-20261101'


def main():
    store=Store();reg=json.loads((ART/'REGISTERED.json').read_text());flag=json.loads((ART/'FLAG50_REGISTERED.json').read_text())
    pid=reg['registered']['joint20']['policy_id'];policy=store.policy(pid)
    mainrun=store.run(reg['registered']['joint20']['run_id']);flagr=store.run(flag['run_id'])
    root=DATA/'sessions/front-support-joint20-consolidated-20261101';root.mkdir(exist_ok=False)
    records=[];specs={}
    for run in [mainrun,flagr]:
        fields=[s['name'] for s in run['signals']];raw=store.table(run['id'],fields=fields).to_pydict()
        specs.update({s['name']:{k:s[k] for k in ['display_name','description','category','unit','joint','quantity','frame_id','source','provenance'] if k in s} for s in run['signals']})
        for media in sorted(run['media'],key=lambda m:int(m['episode'])):
            case=int(media['episode']);indices={int(step):i for i,step in enumerate(raw['_step']) if str(raw['_episode'][i])==str(case) and str(raw['_env'][i])=='0'}
            assert len(media['source_steps'])==media['validation']['decoded_frames']
            records.append(dict(run=run['id'],case=case,media=media,raw=raw,fields=fields,lookup=indices))
    specs['time_s']={'display_name':'통합 영상 재생 시각(물리 시각 아님)','unit':'s','category':'시간'}
    for key,label,unit in [('compilation/source_case','원본 시도 번호',''),('compilation/source_step','원본 정책 step',''),('compilation/source_physics_time','원본 실제 물리 시각','s')]:specs[key]={'display_name':label,'unit':unit,'category':'원본 연결'}
    fields=list(specs);frame=0;chapters=[]
    with (root/'trace.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['env_id','episode_id','step',*fields])
        for entry in records:
            m=entry['media'];raw=entry['raw'];start=frame
            for step,stamp in zip(m['source_steps'],m['frame_times']):
                i=entry['lookup'][step];assert abs(raw['_time'][i]-stamp)<1e-7
                row={name:raw[name][i] for name in entry['fields']};row.update(time_s=frame/25.,**{
                    'compilation/source_case':entry['case'],'compilation/source_step':step,'compilation/source_physics_time':stamp})
                writer.writerow([0,0,frame,*[row.get(name,'') for name in fields]]);frame+=1
            chapters.append(dict(case=entry['case'],start_frame=start,end_frame=frame-1,
                start_time=start/25.,end_time=(frame-1)/25.,source_run=entry['run'],source_file=m['file']['path'],
                source_episode=m['episode'],source_steps=m['source_steps'],source_frame_times=m['frame_times']))
    playlist=root/'concat_sources.txt'
    playlist.write_text(''.join("file '"+e['media']['file']['path'].replace("'","'\\''")+"'\n" for e in records))
    movie=root/'joint20_all33_1x.mp4'
    command=[imageio_ffmpeg.get_ffmpeg_exe(),'-v','warning','-f','concat','-safe','0','-i',str(playlist),'-map','0:v:0','-c','copy','-movflags','+faststart',str(movie)]
    subprocess.run(command,check=True)
    shutil.copytree(Path(mainrun['session_root'])/'robot',root/'robot')
    robot={k:mainrun['robot'][k] for k in ['packages','label','joints','base_pose','scene_boxes']};robot['urdf']='robot/go2.urdf'
    #Use the source manifest's declarative joints, not derived Rerun internals.
    robot['joints']=json.loads((Path(mainrun['session_root'])/'session.json').read_text())['robot']['joints']
    events=[dict(env='0',episode='0',step=c['start_frame'],label=f'case{c["case"]:02d} · 별도 시도 시작',origin='compilation_chapter') for c in chapters]
    media=dict(path=movie.name,label='관절 PPO20 · 33개 시도 통합1배속',source='MuJoCo',fps=25,duration=frame/25.,start_time=0.,
        frame_times=[i/25. for i in range(frame)],playback_rate=1,time_mapping='compiled_elapsed_seconds',width=960,height=640,env='0',episode='0')
    note='같은 관절PPO20의 순서고정32개+접촉이동진단case50을 한 영상으로 묶었습니다. 장면이 바뀔 때 별도로 초기화한 시도입니다. 한 번의 연속 하강이 아닙니다. 성공률은 원평가104/128이며33개영상비율이아닙니다.'
    manifest=dict(schema_version=1,policy_id=pid,model_sha256=policy['model_source']['sha256'],execution_identity=execution_identity(policy),
        trace='trace.csv',signal_specs=specs,robot=robot,media=[media],events=events,
        metadata=dict(name='관절 PPO20 · 통합영상 하나(33개 개별 시도)',context=note,display_note=note,
            outcome_scope='원래성공·실패를보존한모음입니다. 첫발완전안정후후행/부드러운착지/미세미끄럼0을보장하지않습니다.',
            default_step=0,state_timing='presentation compilation25fps; source policy20ms and source physics time retained separately',
            time_alignment='compiled_playback_clock_not_original_physical_clock',
            conditions={'height_cm':7,'landing_depth_cm':40,'friction':.4,'source_initial_offset':12950000,'compiled_trials':33},
            missing=['case50의547입력·교정활성','실제구동토크','Isaac영상','실물센서'],
            compilation_chapters=chapters,independent_episode_boundaries_explicit=True))
    (root/'session.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));run=import_session(store,root)
    policy['preferred_run_id']=run['id'];store.save_policy(policy)
    with store.connect() as c:tree=json.loads(c.execute('select document from workspace_tree where id=1').fetchone()[0])
    parent=next(n['parent_id'] for n in tree['nodes'] if n['id']==reg['pages'][0]['page_id'])
    t=apply_action(store,dict(op='add_folder',name='개별 시도·비교 상세(원본 보존)',parent_id=parent));detail=t['last_created_id']
    for old in reg['pages']+[{'page_id':flag['page_id']}]:apply_action(store,dict(op='move',id=old['page_id'],parent_id=detail))
    t=apply_action(store,dict(op='add_page',name='81% 정책 · 통합 영상',parent_id=parent,
        target={'policy_id':pid,'view':'signals','run_id':run['id'],'env':'0','episode':'0','step':0,'state':{'replayOpen':True}}));page=t['last_created_id']
    apply_action(store,dict(op='move',id=page,parent_id=parent,before_id=detail))
    result=dict(policy_id=pid,run_id=run['id'],page_id=page,video=str(movie),video_frames=frame,duration_seconds=frame/25.,
        trial_count=33,one_video_one_episode_presentation_only=True,original_trials_and_files_preserved=True,
        source_runs=[mainrun['id'],flagr['id']],url=f'http://127.0.0.1:8765/?policy={pid}&view=signals&page={page}')
    (ART/'CONSOLIDATED.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(result)


if __name__=='__main__':main()
