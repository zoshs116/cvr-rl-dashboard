"""Convert one captured PX4/Gazebo flight to an Inspector session.

Requires numpy and pyulog (the PX4 Python environment provides both).
Run the controller/session import commands with the dashboard Python afterward.
"""
import argparse
import bisect
import csv
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from pyulog import ULog


def save(path,doc):path.write_text(json.dumps(doc,ensure_ascii=False,indent=2,allow_nan=False))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path);p.add_argument('--ulog',type=Path,required=True)
    p.add_argument('--px4',type=Path,required=True);p.add_argument('--scripts',type=Path,required=True)
    p.add_argument('--gray-scene',action='store_true',help='Render only the Rerun environment in neutral gray')
    p.add_argument('--skip-source',action='store_true',help='A specialized converter will write the actual controller source manifest')
    p.add_argument('--world',type=Path,help='Actual captured SDF world')
    a=p.parse_args();root=a.root.resolve();capture=json.loads((root/'capture.json').read_text());flight=json.loads((root/'flight.json').read_text())
    if not flight['success']:raise ValueError('Flight did not finish successfully')
    begin=min(s['t'] for s in flight['samples'] if s['t']>1)-2
    end=next(e['t'] for e in flight['events'] if e['event']=='finished')+.35
    poses=[json.loads(l) for l in (root/'gazebo-pose.jsonl').read_text().splitlines()]
    poses=[s for s in poses if begin-.15<=s['t']<=end+.15]
    times=np.array([s['t'] for s in poses]);origin=float(times[0]);specs={};columns={}
    def add(name,values,label,unit='',category='비행',frame='',source='',provenance='measured',description=''):
        columns[name]=np.asarray(values,dtype=float)
        specs[name]={'display_name':label,'unit':unit,'category':category,'frame_id':frame,'source':source,'provenance':provenance,'description':description or source}
    # Gazebo's model frame precedes x500_base's included +0.24 m base_link frame.
    q=np.array([s['quaternion_xyzw'] for s in poses]);q/=np.linalg.norm(q,axis=1)[:,None]
    xyz=np.array([s['position'] for s in poses]);x,y,z,w=q.T
    base=xyz+.24*np.column_stack((2*(x*z+w*y),2*(y*z-w*x),1-2*(x*x+y*y)))
    for i,axis in enumerate('xyz'):
        add('base/'+axis,base[:,i],f'Gazebo 실제 위치 · {axis.upper()}','m','몸체·자세','world','Gazebo Pose_V + SDF base_link rigid offset','recorded_sim_state')
        add('base/v'+axis,np.gradient(base[:,i],times),f'Gazebo 위치에서 계산한 {axis.upper()} 속도','m/s','몸체·자세','world','Gazebo base_link position finite difference','derived')
    for i,axis in enumerate('xyzw'):add('base/q'+axis,q[:,i],f'Gazebo 실제 자세 · Q{axis.upper()}','','몸체·자세','world','Gazebo Pose_V.orientation','recorded_sim_state')
    recorded_rotors=all(all(f'rotor_{i}' in row.get('rotor_quaternion_xyzw',{}) for i in range(4)) for row in poses)
    if recorded_rotors:
        for i in range(4):
            rotor_q=np.array([row['rotor_quaternion_xyzw'][f'rotor_{i}'] for row in poses],dtype=float)
            rotor_q/=np.linalg.norm(rotor_q,axis=1)[:,None]
            rx,ry,rz,rw=rotor_q.T
            angle=np.arctan2(2*(rw*rz+rx*ry),1-2*(ry*ry+rz*rz))
            name=f'rotor/{i}/angle'
            add(name,angle,f'프로펠러 {i+1} · Gazebo 표시 회전각','rad','구동·한계','model',
                f'Gazebo Pose_V.rotor_{i}.orientation','recorded_sim_state',
                '기록된 Gazebo 프로펠러 관절의 Z축 회전각입니다. Gazebo 모델의 시각화는 실제 모터 속도보다 10배 느리게 회전합니다. 각도는 −π~π 범위입니다.')
            specs[name].update(joint=f'rotor_{i}_joint',quantity='position')
    shutil.copy2(a.ulog,root/'flight.ulg');u=ULog(str(root/'flight.ulg'))
    log_end=max(float(d.data['timestamp'][-1]/1e6) for d in u.data_list if len(d.data.get('timestamp',[])))
    def sample(topic,field,max_age=.15):
        d=u.get_dataset(topic).data;t=np.asarray(d['timestamp'],float)/1e6
        idx=np.searchsorted(t,times,side='right')-1;safe=np.maximum(idx,0)
        values=np.asarray(d[field],float)[safe].copy()
        values[(idx<0)|(times-t[safe]>max_age)|(times>log_end)]=np.nan
        return values
    for i,axis in enumerate('xyz'):
        label=['북','동','하'][i]
        add('ekf/'+axis,sample('vehicle_local_position',axis),f'EKF2 추정 · {label}','m','추정·오차','px4_local_NED','ULog.vehicle_local_position.'+axis,'estimated')
        add('ekf/v'+axis,sample('vehicle_local_position','v'+axis),f'EKF2 추정 속도 · {label}','m/s','몸체·자세','px4_local_NED','ULog.vehicle_local_position.v'+axis,'estimated')
        add('goal/'+axis,sample('trajectory_setpoint',f'position[{i}]'),f'PX4 위치 목표 · {label}','m','목표·경로','px4_local_NED',f'ULog.trajectory_setpoint.position[{i}]','command','Offboard 비행 중 ROS 2가 보낸 목표이며, 착륙 모드에서는 PX4 내부 착륙 목표가 포함될 수 있습니다.')
        add('tracking/error_'+axis+'_m',columns['goal/'+axis]-columns['ekf/'+axis],f'명령 추종 오차 · {label}','m','추정·오차','px4_local_NED','PX4 trajectory setpoint minus EKF2 local position','derived','같은 PX4 local NED 좌표의 목표 − 추정 위치. 추정기의 실제 위치 정확도와는 다릅니다.')
    add('ekf/altitude_m',-columns['ekf/z'],'EKF2 고도 (local 원점 기준)','m','몸체·자세','px4_local_up','-ULog.vehicle_local_position.z','estimated')
    add('goal/altitude_m',-columns['goal/z'],'목표 고도 (local 원점 기준)','m','목표·경로','px4_local_up','-ULog.trajectory_setpoint.position[2]','command')
    err=np.column_stack([columns['tracking/error_'+axis+'_m'] for axis in 'xyz'])
    add('tracking/error_xy_m',np.linalg.norm(err[:,:2],axis=1),'수평 추종 오차','m','추정·오차','px4_local_NED','norm(setpoint.xy - EKF2.xy)','derived')
    add('tracking/error_3d_m',np.linalg.norm(err,axis=1),'3D 추종 오차','m','추정·오차','px4_local_NED','norm(setpoint.xyz - EKF2.xyz)','derived')
    for field,label in [('cs_gnss_pos','GPS 위치 융합'),('cs_ev_pos','카메라 위치 융합'),('cs_ev_hgt','카메라 높이 융합'),('cs_ev_vel','카메라 속도 융합'),('cs_ev_yaw','카메라 방향 융합')]:
        add('fusion/'+field,sample('estimator_status_flags',field,2),label,'bool','수집 상태','','ULog.estimator_status_flags.'+field)
    for field,label in [('arming_state','시동 상태 (1 해제 / 2 시동)'),('nav_state','PX4 모드 (14 Offboard / 18 Land)')]:
        add('status/'+field,sample('vehicle_status',field,2),label,'code','단계·종료','','ULog.vehicle_status.'+field)
    add('status/landed',sample('vehicle_land_detected','landed',2),'착륙 감지','bool','단계·종료','','ULog.vehicle_land_detected.landed')
    for i in range(4):add(f'motor/{i}_command',sample('actuator_motors',f'control[{i}]'),f'모터 {i+1} 정규화 명령','normalized','구동·한계','body_FRD',f'ULog.actuator_motors.control[{i}]','command','PX4 모터 출력 명령입니다. 측정 RPM·토크가 아닙니다.')
    for field,label in [('xy_valid','수평 위치 유효'),('z_valid','수직 위치 유효')]:add('quality/'+field,sample('vehicle_local_position',field),label,'bool','수집 상태','','ULog.vehicle_local_position.'+field)
    samples=sorted([s for s in flight['samples'] if s['t']>1],key=lambda s:s['t']);st=[s['t'] for s in samples]
    phases=list(dict.fromkeys(s['phase'] for s in samples))
    for field,label in [('phase','비행 단계'),('waypoint','사각형 경유점')]:
        values=[]
        for t in times:
            i=bisect.bisect_right(st,t)-1
            values.append(np.nan if i<0 or t-st[i]>.3 else phases.index(samples[i][field]) if field=='phase' else samples[i][field])
        add('flight/'+field,values,label,'code','단계·종료','','fly_square.py recorded telemetry')
    with (root/'trace.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['env_id','episode_id','step','time_s',*columns])
        for i,t in enumerate(times):writer.writerow(['0','0',i,format(t-origin,'.9f'),*[float(v[i]) if np.isfinite(v[i]) else '' for v in columns.values()]])
    media=[]
    for entry in capture['media']:
        ft=entry['frame_times'];first=bisect.bisect_left(ft,begin);last=bisect.bisect_right(ft,end)-1
        target=root/(Path(entry['path']).stem+'-flight.mp4')
        subprocess.run(['ffmpeg','-nostdin','-y','-loglevel','error','-i',str(root/entry['path']),'-vf',f'select=between(n\\,{first}\\,{last}),setpts=N/({entry["fps"]}*TB)','-vsync','0','-an','-c:v','libx264','-preset','veryfast','-crf','23','-pix_fmt','yuv420p','-movflags','+faststart',str(target)],check=True)
        media.append({k:v for k,v in entry.items() if k not in ['clock_receive_age_s']}|{'path':target.name,'duration':(last-first+1)/entry['fps'],'start_time':ft[first]-origin,'frame_times':[t-origin for t in ft[first:last+1]]})
    # Use recorded rotor orientations when present; keep older captures compatible.
    models=a.px4/'Tools/simulation/gz/models';robotdir=root/'robot';robotdir.mkdir(exist_ok=True)
    for name in ['x500_base','OakD-Lite']:shutil.copytree(models/name,robotdir/name,dirs_exist_ok=True)
    urdf=ET.Element('robot',name='gazebo_x500_depth');ET.SubElement(urdf,'link',name='base_link')
    for model_name,offset in [('x500_base',np.array([0,0,0.])),('OakD-Lite',np.array([.12,.03,.002]))]:
        model=ET.parse(models/model_name/'model.sdf').getroot().find('model')
        for link in model.findall('link'):
            name=link.get('name');values=np.fromstring(link.findtext('pose','0 0 0 0 0 0'),sep=' ')
            if name=='base_link':dest=urdf.find('link')
            else:
                animated=recorded_rotors and name.startswith('rotor_')
                dest=ET.SubElement(urdf,'link',name=name);j=ET.SubElement(urdf,'joint',name=name+'_joint' if animated else name+'_display_fixed',type='continuous' if animated else 'fixed')
                ET.SubElement(j,'parent',link='base_link');ET.SubElement(j,'child',link=name)
                ET.SubElement(j,'origin',xyz=' '.join(map(str,values[:3]+offset)),rpy=' '.join(map(str,values[3:])))
                if animated:ET.SubElement(j,'axis',xyz='0 0 1')
            for visual in link.findall('visual'):
                mesh=visual.find('geometry/mesh')
                if mesh is None:continue
                destv=ET.SubElement(dest,'visual',name=visual.get('name').replace('/','_'))
                pose=visual.findtext('pose','0 0 0 0 0 0').split();ET.SubElement(destv,'origin',xyz=' '.join(pose[:3]),rpy=' '.join(pose[3:]))
                geom=ET.SubElement(destv,'geometry');uri=mesh.findtext('uri').removeprefix('model://')
                ET.SubElement(geom,'mesh',filename=uri,scale=mesh.findtext('scale','1 1 1'))
                mat=ET.SubElement(destv,'material',name='source_visual');ET.SubElement(mat,'color',rgba='.22 .25 .30 1' if 'prop' not in uri else '.12 .14 .18 1')
    ET.ElementTree(urdf).write(robotdir/'x500_depth.urdf',encoding='utf-8',xml_declaration=True)
    world=a.world or a.px4/'Tools/simulation/gz/worlds/nongps_room.sdf';shutil.copy2(world,root/'nongps_room.sdf');boxes=[]
    for model in ET.parse(world).findall('.//world/model'):
        visual=model.find('link/visual');box=visual.find('geometry/box') if visual is not None else None
        if box is None:continue
        pos=list(map(float,model.findtext('pose','0 0 0 0 0 0').split()));size=list(map(float,box.findtext('size').split()))
        if any(abs(v)>1e-9 for v in pos[3:]):raise ValueError('Scene box rotation requires explicit support')
        color=list(map(float,visual.findtext('material/diffuse','.8 .8 .8 1').split()))
        boxes.append({'name':model.get('name'),'center':pos[:3],'half_size':[s/2 for s in size],'color':[round(v*255) for v in color[:3]]})
    boxes.append({'name':'ground_plane','center':[0,0,-.025],'half_size':[6,6,.025],'color':[205,208,210]})
    src=root/'source';src.mkdir(exist_ok=True)
    code_files=['fly_square.py','odom_to_px4.py','slam_sim.launch.py','run_nongps_sim.sh','run_nongps_flight.sh']
    for name in ([] if a.skip_source else code_files):shutil.copy2(a.scripts/name,src/name)
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=a.px4,text=True).strip()
    (src/'px4-version.json').write_text(json.dumps({'version':'v1.17.0','commit':commit}))
    save(root/'controller.json',{'schema_version':1,'kind':'controller','name':'PX4 드론 · Gazebo 카메라 비행','algorithm':'PX4 · ROS 2 Offboard','description':'이륙 → 20초 호버 → 한 변 2m 사각형 → 착륙. PX4 기본 제어기와 Python 경로 명령을 사용한 SITL 실행입니다.','code':'source/fly_square.py','control_dt':.1,'config':{'deployment':{'altitude_m':1.5,'side_m':2,'speed_m_s':.5,'hover_s':20,'require_vision':True}},'execution_stack':[{'name':n,'path':'source/'+n} for n in [*code_files,'px4-version.json']],'controller_flow':[{'title':'카메라 위치 추정','value':'Gazebo RGB-D → RTAB-Map','description':'연속된 RGB·깊이 영상으로 이동을 추정합니다.'},{'title':'상태 융합','value':'PX4 EKF2','description':'카메라 추정과 IMU 등을 합쳐 비행 상태를 추정합니다.'},{'title':'경로 명령','value':'ROS 2 · Offboard 10 Hz','description':'Python 코드가 호버·사각형의 위치 목표를 보냅니다.'},{'title':'기체 제어','value':'PX4 → 모터 → Gazebo','description':'기본 위치·자세 제어기가 모터 명령을 계산합니다.'}],'controller_io':[{'title':'추정 위치와 목표','description':'EKF2 위치와 Offboard 목표는 PX4 local NED입니다. 목표 − 추정 위치로 추종 오차를 계산합니다.'},{'title':'Gazebo 실제 위치','description':'Gazebo Pose_V와 실제 SDF 장착 위치로 세계 ENU의 base_link 자세를 재생합니다. local NED 추정 위치와 원점이 달라 직접 빼지 않습니다.'},{'title':'출력과 센서','description':'정규화 모터 명령·카메라 융합 플래그를 기록했습니다. 측정 토크·RPM·RL 관측과 보상은 수집하지 않았습니다.'}],'system_overview':{'title':'이번 시연의 범위','note':'실물 드론을 연결하지 않은 가상 비행입니다.','items':[{'title':'QGroundControl 5.0.8','description':'연결·상태 확인용 지상국입니다. PX4 펌웨어와 제어 코드의 버전은 바꾸지 않았습니다.'},{'title':'카메라 기반 위치','description':'이번 비행의 GPS 위치 융합은 꺼져 있고 외부 비전 위치·높이·속도·방향을 융합했습니다.'},{'title':'강화학습','description':'학습된 정책을 실행하지 않았습니다. 학습·보상 자료는 이 실행에 해당하지 않습니다.'}]}})
    labels={'hover_started':'호버 시작','hover_finished':'20초 호버 완료','landing_requested':'착륙 명령','finished':'착륙·시동 해제 완료'}
    events=[]
    for i,e in enumerate(flight['events']):
        label=f'사각형 경유점 {e["index"]+1}/5' if e['event']=='waypoint_reached' else labels.get(e['event'],e['event'])
        step=int(np.argmin(np.abs(times-e['t'])))
        events.append({'id':'flight-event-'+str(i),'env':'0','episode':'0','step':step,'label':label,'name':label,'origin':'recorded_event','source_time_s':e['t']-origin})
    condition={'PX4':'v1.17.0','Gazebo':'Harmonic 8.15.0','ROS 2':'Humble','기체':'x500_depth (시뮬레이션)','QGC':'5.0.8','목표':'1.5m 고도 / 20초 호버 / 한 변 2m / 0.5m/s','위치 추정':'RTAB-Map RGB-D → PX4 EKF2 / GPS 비사용','모델 재생':'원본 SDF 메시·기체 자세·프로펠러 회전각' if recorded_rotors else '원본 SDF 메시·고정 장착 변환 / 프로펠러 회전각 미수집'}
    save(root/'session.json',{'schema_version':1,'trace':'trace.csv','media':media,'robot':{'urdf':'robot/x500_depth.urdf','label':'Gazebo x500_depth · 실제 위치 재생','scene_color_mode':'gray' if a.gray_scene else 'source','joints':[{'name':f'rotor_{i}_joint','label':f'프로펠러 {i+1}','position':f'rotor/{i}/angle'} for i in range(4)] if recorded_rotors else [],'base_pose':{'position':['base/x','base/y','base/z'],'quaternion_xyzw':['base/qx','base/qy','base/qz','base/qw']},'scene_boxes':boxes},'signal_specs':specs,'events':events,'metadata':{'name':'카메라 기반 사각형 · 동기화 재시연','simulator':'Gazebo','paired_playback':True,'display_note':'GPS 비사용 · 카메라 위치 융합 · PX4 기본 제어 + 경로 코드 · RL 학습 없음. 대시보드용으로 같은 동작을 재시연했습니다.','context':'외부 화면은 캡처 직전 받은 Gazebo clock에 연결했습니다(GUI 렌더 지연 미측정). 기체 RGB 영상은 Image.header.stamp 원본 시각입니다. 모든 영상 프레임과 신호는 같은 실행에서 수집했습니다.','conditions':condition,'missing':['학습 정책·RL 보상 (해당 없음)','측정 모터 RPM·토크',*(['프로펠러 회전각'] if not recorded_rotors else [])],'rendering':{'scene_color_mode':'gray' if a.gray_scene else 'source','rotor_motion':'recorded Gazebo link orientations' if recorded_rotors else 'unavailable','note':'회색은 Rerun 표시 설정입니다. 컬러 카메라·Gazebo 영상과 시뮬레이션 환경은 유지했습니다.'},'phase_codes':dict(enumerate(phases)),'source_clock':{'type':'Gazebo simulation seconds','origin_s':origin},'resampling':'ULog channels use previous sample, max age 0.15s (status 2s); missing remains empty. Body velocity is finite difference of Gazebo pose.'}})
    print(json.dumps({'rows':len(times),'signals':len(columns),'duration_s':times[-1]-origin,'media_frames':[len(m['frame_times']) for m in media],'source_origin_s':origin}))


if __name__=='__main__':main()
