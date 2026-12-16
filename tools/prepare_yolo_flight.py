"""Extend the existing Gazebo session converter with paired YOLO/RGB-D data."""
import argparse
import bisect
import csv
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import numpy as np
from pyulog import ULog

DASH=Path('/home/hyeon/policy-inspector')
DEMO=Path('/home/hyeon/drone_yolo_ws')
PX4=Path('/home/hyeon/PX4-Autopilot')

def save(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False))
def rows(path):return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
def rotation(q):
    x,y,z,w=q;return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
        [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])

def add_offboard_commands(trace,samples,times,add):
    """Keep script command state separate from sparsely logged PX4 targets."""
    stamps=[row['t'] for row in samples];commands=[]
    for at in times:
        index=bisect.bisect_right(stamps,at)-1;row=samples[index] if index>=0 else None
        commands.append(row['setpoint'] if row and at-row['t']<=.3 and row['phase'] in ['ARMING','FLY'] and row.get('setpoint') is not None else [np.nan]*3)
    commands=np.asarray(commands,dtype=float)
    for i,axis in enumerate('xyz'):
        add('offboard/goal/'+axis,commands[:,i],f'비행 코드 목표 · {axis.upper()}','m','목표·경로','px4_local_NED',
            'flight.json samples[].setpoint: script command state sampled with ROS 2 local-position callbacks; not PX4 receipt confirmation','command')
    position=np.array([[float(row.get('ekf/'+axis) or 'nan') for axis in 'xy'] for row in trace])
    add('offboard/tracking_error_xy_m',np.linalg.norm(commands[:,:2]-position,axis=1),'비행 코드 목표까지 수평 오차','m','추정·오차','px4_local_NED',
        'norm(recorded script command state.xy - EKF2.xy); active Offboard phases only','derived')

def mesh_arrays(path):
    data=path.read_bytes();size=struct.unpack_from('<I',data,12)[0]
    document=json.loads(data[20:20+size]);binary=memoryview(data)[28+size:];vertices=[];faces=[]
    def array(index):
        a=document['accessors'][index];v=document['bufferViews'][a['bufferView']]
        dtype=np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]);width={'SCALAR':1,'VEC3':3}[a['type']]
        return np.ndarray((a['count'],width),dtype=dtype,buffer=binary,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',dtype.itemsize*width),dtype.itemsize))
    def walk(index,parent):
        node=document['nodes'][index];local=np.eye(4)
        if 'matrix' in node:local=np.asarray(node['matrix']).reshape(4,4).T
        else:
            local[:3,:3]=rotation(node.get('rotation',[0,0,0,1]))@np.diag(node.get('scale',[1,1,1]));local[:3,3]=node.get('translation',[0,0,0])
        world=parent@local
        if 'mesh' in node:
            for primitive in document['meshes'][node['mesh']]['primitives']:
                v=array(primitive['attributes']['POSITION']);idx=array(primitive['indices']).reshape(-1,3)
                offset=sum(len(a) for a in vertices);vertices.append(v@world[:3,:3].T+world[:3,3]);faces.append(idx+offset)
        for child in node.get('children',[]):walk(child,world)
    for index in document['scenes'][document.get('scene',0)]['nodes']:walk(index,np.eye(4))
    vertices=np.concatenate(vertices);roll=.04;r=np.array([[1,0,0],[0,math.cos(roll),-math.sin(roll)],[0,math.sin(roll),math.cos(roll)]])
    return vertices@r.T+[0,0,.02],np.concatenate(faces).astype(np.uint32)

def main():
    p=argparse.ArgumentParser();p.add_argument('run',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    run=a.run.resolve();root=a.output.resolve();root.mkdir(parents=True,exist_ok=True)
    if not json.loads((run/'verification.json').read_text())['passed']:raise ValueError('시뮬 검증 실패')
    capture=json.loads((run/'capture/capture.json').read_text())
    if capture['errors']:raise ValueError(capture['errors'])
    shutil.copytree(run/'capture',root,dirs_exist_ok=True)
    shutil.copy2(root/'poses.jsonl',root/'gazebo-pose.jsonl');shutil.copy2(run/'flight.json',root/'flight.json')
    ulogs=list((run/'px4/log').rglob('*.ulg'))
    if len(ulogs)!=1:raise ValueError('해당 실행의 PX4 로그를 하나로 확인하지 못했습니다.')
    subprocess.run([sys.executable,str(DASH/'tools/prepare_gazebo_flight.py'),str(root),'--ulog',str(ulogs[0]),
        '--px4',str(PX4),'--scripts',str(DEMO),'--world',str(DEMO/'assets/yolo_room.sdf'),'--gray-scene','--skip-source'],check=True)
    doc=json.loads((root/'session.json').read_text());origin=doc['metadata']['source_clock']['origin_s']
    with (root/'trace.csv').open() as stream:trace=list(csv.DictReader(stream))
    times=np.array([float(r['time_s'])+origin for r in trace]);specs=doc['signal_specs'];ulog=ULog(str(root/'flight.ulg'));missing=[]
    def add(name,values,label,unit='',category='사람 감지·정지',frame='',source='',provenance='measured'):
        for row,value in zip(trace,values):row[name]=float(value) if np.isfinite(value) else ''
        specs[name]={'display_name':label,'unit':unit,'category':category,'frame_id':frame,'source':source,
            'provenance':provenance,'description':source}
    def sample(topic,field,max_age=.2):
        try:d=ulog.get_dataset(topic).data;t=np.asarray(d['timestamp'],float)/1e6;v=np.asarray(d[field],float)
        except (KeyError,IndexError,ValueError):missing.append(topic+'.'+field);return np.full(len(times),np.nan)
        idx=np.searchsorted(t,times,side='right')-1;safe=np.maximum(idx,0);values=v[safe].copy()
        values[(idx<0)|(times-t[safe]>max_age)]=np.nan;return values
    for topic,field,label,unit,category in [
        *[('sensor_combined',f'accelerometer_m_s2[{i}]',f'IMU 가속도계 · {axis}','m/s²','IMU·기압') for i,axis in enumerate('XYZ')],
        *[('sensor_combined',f'gyro_rad[{i}]',f'IMU 자이로 · {axis}','rad/s','IMU·기압') for i,axis in enumerate('XYZ')],
        ('vehicle_air_data','baro_pressure_pa','기압','Pa','IMU·기압'),
        ('vehicle_air_data','baro_alt_meter','기압 고도','m','IMU·기압'),
        ('vehicle_air_data','baro_temp_celcius','기압계 온도','°C','IMU·기압'),
        *[('vehicle_visual_odometry',f'position[{i}]',f'카메라 오도메트리 위치 · {axis}','m','비전 위치 추정') for i,axis in enumerate('XYZ')],
        *[('vehicle_visual_odometry',f'position_variance[{i}]',f'비전 위치 분산 · {axis}','m²','비전 위치 추정') for i,axis in enumerate('XYZ')],
        *[('vehicle_angular_velocity',f'xyz[{i}]',f'몸체 각속도 · {axis}','rad/s','몸체·자세') for i,axis in enumerate('XYZ')],
        ('battery_status','voltage_v','시뮬 배터리 전압','V','전원'),('battery_status','remaining','시뮬 배터리 잔량','ratio','전원')]:
        values=sample(topic,field,2 if topic=='battery_status' else .2)
        if np.isfinite(values).any():add('sensor/'+topic+'/'+field,values,label,unit,category,'body_FRD' if topic=='sensor_combined' else '',f'ULog.{topic}.{field}','estimated' if topic=='vehicle_visual_odometry' else 'recorded_sim_state')
    gates=rows(run/'gate-events.jsonl');detections=rows(run/'detections.jsonl');poses=rows(root/'poses.jsonl')
    timestamp_cache={}
    def previous(source,at):
        if id(source) not in timestamp_cache:timestamp_cache[id(source)]=[r['t'] for r in source]
        stamps=timestamp_cache[id(source)]
        idx=bisect.bisect_right(stamps,at)-1
        return source[idx] if idx>=0 else None
    gate_rows=[previous(gates,t) for t in times];det_rows=[previous(detections,t) for t in times]
    add('yolo/person',[float(r['person_detected']) if r and t-r['image_stamp']<=1 else np.nan for r,t in zip(det_rows,times)],'사람 검출','bool',source='YOLO11n on actual Gazebo RGB image')
    add('yolo/height_ratio',[r['height_ratio'] if r and t-r['image_stamp']<=1 else np.nan for r,t in zip(det_rows,times)],'사람 박스 높이 비율','ratio',source='YOLO box height / image height',provenance='derived')
    add('yolo/confidence',[max((b['confidence'] for b in r['boxes']),default=0) if r and t-r['image_stamp']<=1 else np.nan for r,t in zip(det_rows,times)],'사람 검출 신뢰도','ratio',source='YOLO11n person box confidence')
    add('yolo/inference_ms',[r['inference_ms'] if r else np.nan for r in det_rows],'YOLO 추론 시간','ms',source='Detector monotonic timer')
    add('safety/pause',[float(r['pause']) if r else 1 for r in gate_rows],'사람 감지 정지 신호','bool',source='Recorded /safety/pause gate transitions',provenance='command')
    add('safety/reason',[{'clear':0,'person_close':1,'detector_stale':2}[r['reason']] if r else 2 for r in gate_rows],'정지 사유 · 0 정상 / 1 사람 / 2 감지 끊김','code',source='gate-events.jsonl')
    add('motion/speed',np.sqrt(sum(np.asarray([float(r.get('ekf/v'+axis) or 'nan') for r in trace])**2 for axis in 'xyz')),'기체 이동 속도','m/s','몸체·자세',source='norm(EKF2 velocity)',provenance='derived')
    for i,axis in enumerate('xyz'):
        add('scene/person/'+axis,[previous(poses,t).get('person',{}).get('position',[np.nan]*3)[i] if previous(poses,t) else np.nan for t in times],f'사람 모델 지정 위치 · {axis.upper()}','m','장면·사람','world','Accepted Gazebo set_pose command for static person model','command')
    for i,axis in enumerate('xyzw'):
        add('scene/person/q'+axis,[previous(poses,t).get('person',{}).get('quaternion_xyzw',[np.nan]*4)[i] if previous(poses,t) else np.nan for t in times],f'사람 모델 지정 자세 · Q{axis.upper()}','','장면·사람','world','Accepted Gazebo set_pose command for static person model','command')
    add_offboard_commands(trace,json.loads((run/'flight.json').read_text())['samples'],times,add)
    with (root/'trace.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(trace[0]));writer.writeheader();writer.writerows(trace)
    # Same x500 mesh and recorded rotors as the existing dashboard, plus the rear camera.
    urdf=root/'robot/x500_depth.urdf';tree=ET.parse(urdf);robot=tree.getroot()
    front=next(link for link in robot.findall('link') if link.get('name')=='camera_link')
    import copy
    rear=copy.deepcopy(front);rear.set('name','vo_camera_link');robot.append(rear)
    joint=ET.SubElement(robot,'joint',name='vo_camera_display_fixed',type='fixed');ET.SubElement(joint,'parent',link='base_link');ET.SubElement(joint,'child',link='vo_camera_link');ET.SubElement(joint,'origin',xyz='-.12 -.03 .002',rpy='0 0 3.14159265');tree.write(urdf)
    # Triangulated source mesh, driven by accepted static-model scene commands.
    person_glb=root/'person.glb'
    subprocess.run([str(DASH/'.venv/bin/python'),'-c','from backend.display_assets import convert;from pathlib import Path;import sys;convert(Path(sys.argv[1]),Path(sys.argv[2]))',str(DEMO/'assets/person_standing/meshes/standing.dae'),str(person_glb)],cwd=DASH,check=True)
    vertices,triangles=mesh_arrays(person_glb);np.savez(root/'person-mesh.npz',vertices=vertices,triangles=triangles)
    doc['robot']['label']='Gazebo x500 · YOLO + RGB-D 위치 추정'
    doc['robot']['scene_meshes']=[{'name':'person','file':'person-mesh.npz','color':[65,110,175,255],
        'pose':{'position':['scene/person/'+axis for axis in 'xyz'],'quaternion_xyzw':['scene/person/q'+axis for axis in 'xyzw']}}]
    frames=[];cloud_checks=[];fx=320/(2*math.tan(1.274/2));intrinsics=[[fx,0,160],[0,fx,120],[0,0,1]]
    sensor_dir=root/'frames'
    for source in capture['sensor_frames']:
        t=source['t'];idx=int(np.searchsorted(times,t,side='left'))
        if idx>=len(times) or t<times[0] or t>times[-1]:continue
        frame={k:v for k,v in source.items() if k not in ['t','meter']}
        frame.update(step=idx,time_s=t-origin,env='0',episode='0',clock_id='gazebo_sim',tolerance_steps=0)
        if frame['kind']=='depth':
            frame.update(depth_units_per_meter=1.,unit='m',camera_matrix=intrinsics,resolution=[320,240])
            depth=np.load(root/source['path'],allow_pickle=False);vv,uu=np.mgrid[0:depth.shape[0]:4,0:depth.shape[1]:4];zz=depth[::4,::4]
            valid=np.isfinite(zz)&(zz>.2)&(zz<12)
            optical=np.column_stack(((uu[valid]-160)*zz[valid]/fx,(vv[valid]-120)*zz[valid]/fx,zz[valid]))
            qpose=previous(poses,t)
            if qpose:
                # Verified SDF: rear camera link (-.12,-.03,.242), yaw pi;
                # sensor local offset (.01233,-.03,.01878). Optical axes right/down/forward.
                points=optical@np.array([[0,1,0],[0,0,-1],[-1,0,0]])+[-.13233,0,.26078]
                points=points@rotation(qpose['quaternion_xyzw']).T+qpose['position']
                path='frames/points-'+Path(source['path']).stem+'.npy';np.save(root/path,points.astype(np.float32),allow_pickle=False)
                frames.append({'id':'후방 깊이에서 계산한 3D 점군','kind':'pointcloud','role':'simulation_sensor','path':path,
                    'step':idx,'time_s':t-origin,'env':'0','episode':'0','frame_id':'world','clock_id':'gazebo_sim','tolerance_steps':0})
                cloud_checks.append(float(np.mean((np.abs(points[:,0])<=6.15)&(np.abs(points[:,1])<=6.15)&(points[:,2]>=-.15))))
        frames.append(frame)
    for kind,sensor in {(frame['kind'],frame['id']) for frame in frames}:
        group=sorted((frame for frame in frames if frame['kind']==kind and frame['id']==sensor),key=lambda frame:frame['step'])
        gaps=np.diff([frame['step'] for frame in group])
        tolerance=int(math.ceil(float(np.median(gaps))*1.25)) if len(gaps) else 0
        for frame in group:
            frame['tolerance_steps']=tolerance
            if kind=='depth' or kind=='image' and frame['frame_id']!='yolo':frame['role']='recorded_sensor'
    doc['sensor_frames']=frames
    doc['media'].sort(key=lambda media:0 if media['path'].startswith('yolo') else 1 if media['path'].startswith('overview') else 2)
    events=doc['events']
    labels={'person_close':'사람 감지 → 호버','detector_stale':'YOLO 신호 끊김 → 호버','clear':'감지 정상 → 경로 재개'}
    for i,event in enumerate(gates):
        if times[0]<=event['t']<=times[-1]:
            label=labels[event['reason']];idx=int(np.argmin(abs(times-event['t'])))
            events.append({'id':'yolo-gate-'+str(i),'env':'0','episode':'0','step':idx,'label':label,'name':label,'origin':'recorded_event','source_time_s':event['t']-origin})
    for event in events:
        if event['label']=='20초 호버 완료':event['label']=event['name']='3초 호버 완료'
    src=root/'source';src.mkdir(exist_ok=True)
    for file in (DEMO/'src/drone_yolo_demo/drone_yolo_demo').glob('*.py'):shutil.copy2(file,src/file.name)
    for file in [DEMO/'src/drone_yolo_demo/launch/vision.launch.py',DEMO/'scripts/supervise.py',DEMO/'scripts/env.sh',DEMO/'assets/yolo11n.pt']:
        shutil.copy2(file,src/file.name)
    shutil.copy2(run/'verification.json',root/'verification.json')
    controller={'schema_version':1,'kind':'controller','name':'드론 · YOLO 사람 감지·정지·재개','algorithm':'PX4 Offboard + YOLO11n',
        'code':'source/flight.py','control_dt':.1,'description':'카메라 기반 사각형 비행 중 사람 검출 → 호버 → 경로 재개 → 착륙. 강화학습 정책이 아닌 PX4 제어기와 사전학습 인식 모델의 조합입니다.',
        'config':{'deployment':{'altitude_m':1.5,'side_m':2.,'speed_m_s':.4,'hover_s':3.,'person_height_ratio':.4,'release_after_s':1.5,'detector_timeout_s':1.,'require_vision':True}},
        'execution_stack':[{'name':file.name,'path':'source/'+file.name} for file in sorted(src.iterdir()) if file.is_file()],
        'controller_flow':[{'title':'전방 영상 인식','value':'Gazebo RGB → YOLO11n','description':'원본 카메라 픽셀로 사람과 박스를 검출합니다.'},
            {'title':'일시정지 판단','value':'박스 비율 ≥ 0.4 → 호버','description':'신호가 끊겨도 호버하며, 새 결과가 정상으로 돌아오면 경로를 재개합니다.'},
            {'title':'위치 추정','value':'후방 RGB-D → RTAB-Map → EKF2','description':'GPS는 사용하지 않습니다. 전후방 카메라를 분리합니다.'},
            {'title':'기체 제어','value':'ROS 2 목표점 → PX4 → Gazebo','description':'기체·프로펠러 자세는 기록된 상태, 사람 모델 위치는 성공 응답을 받은 장면 명령입니다.'}],
        'controller_io':[{'title':'입력','description':'두 카메라, 깊이 영상, IMU·기압, 비전 오도메트리와 EKF2 상태.'},{'title':'출력','description':'사람 감지 박스·정지 신호·위치 목표·정규화 모터 명령.'}],
        'system_overview':{'title':'검증한 동작','note':'Gazebo 시뮬 전용 · 사람을 감지하면 정지하는 실습입니다.','items':[
            {'title':'검증 결과','description':'실제 영상 검출, 속도 감소, 재개, 사각형 완주와 착륙·시동 해제까지 확인했습니다.'},
            {'title':'학습 여부','description':'사전학습 YOLO11n으로 추론합니다. RL 학습·보상은 해당하지 않습니다.'}]}}
    save(root/'controller.json',controller)
    doc['metadata'].update(name='YOLO 사람 감지 → 호버 → 재개 → 착륙',display_note='전방 YOLO 감지 · 후방 RGB-D 위치 추정 · GPS 비사용 · PX4 기본 제어 · RL 학습 없음',
        paired_playback={'start_time_s':max(media['frame_times'][0] for media in doc['media']),'end_time_s':min(media['frame_times'][-1] for media in doc['media'])},
        context='모든 영상·센서·신호는 같은 실행에서 수집. 센서 영상은 원본 header 시각, 외부 화면은 수신한 시뮬 시각(GUI 지연 미측정).',
        conditions={'기체':'Gazebo x500 · 전방 RGB + 후방 RGB-D','PX4':'v1.17.0','사람 인식':'YOLO11n · 사전학습 가중치','비행':'1.5m 이륙 / 3초 호버 / 2m 사각형 / 0.4m/s','정지 조건':'사람 박스 높이 40% 이상 / 감지 결과 1초 이상 끊김'},
        missing=['학습 정책·RL 보상 (해당 없음)','실물 센서·실물 비행','측정 모터 RPM·토크','라이다 (미장착)'],
        sensor_world_overlay={'verified':True,'source':'Native Gazebo image timestamps + recorded model pose + verified SDF rear camera extrinsics','in_room_fraction_min':min(cloud_checks) if cloud_checks else None},
        reason_codes={'0':'정상','1':'사람 가까움','2':'감지 결과 끊김'},verification=json.loads((run/'verification.json').read_text()),
        sensor_note='전방 RGB는 YOLO, 후방 RGB-D는 RTAB-Map이 사용한 영상 스트림의 저장본입니다. 박스 영상·점군은 표시용 계산 결과입니다. RGB 원본은 1Hz, 깊이·점군은 5Hz로 저장했습니다.',
        sensor_sampling={'rgb_hz':1,'depth_and_pointcloud_hz':5,'trace_hz':'native recorded pose ≈50','video':'source timestamps per frame',
            'display_tolerance':'1.25 × median recorded frame step interval; native frame timestamps retained'})
    save(root/'session.json',doc)
    save(root/'preparation.json',{'source_run':str(run),'origin_s':origin,'rows':len(trace),'signals':len(specs),'sensor_frames':len(frames),'missing_ulog_channels':missing,'pointcloud_room_fraction_min':min(cloud_checks) if cloud_checks else None})
    print((root/'preparation.json').read_text())

if __name__=='__main__':main()
