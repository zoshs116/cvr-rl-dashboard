"""Deserialize archived ROS2 files only. No ROS graph, publishers or robot connection."""
from pathlib import Path
import sqlite3,csv,json,math,hashlib
import numpy as np
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message
from sensor_msgs_py import point_cloud2
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/v54-flat-v18/rosbag';OUT.mkdir(parents=True,exist_ok=True)
BAG=Path('/home/hyeon/HandStand/artifacts/lidar_bags/go2_handstand_walk_pointlio_gyrocal_attempt1/go2_handstand_walk_pointlio_gyrocal_attempt1_0.db3')
conn=sqlite3.connect('file:'+str(BAG)+'?mode=ro',uri=True);topics={id:(name,get_message(type)) for id,name,type in conn.execute('SELECT id,name,type FROM topics')}
start=conn.execute('SELECT min(timestamp) FROM messages').fetchone()[0];tables={};clouds=[];frames={};(OUT/'clouds').mkdir(exist_ok=True)
def header(msg):return float(msg.header.stamp.sec)+float(msg.header.stamp.nanosec)*1e-9
for topic_id,stamp,blob in conn.execute('SELECT topic_id,timestamp,data FROM messages ORDER BY timestamp,id'):
 name,typ=topics[topic_id];msg=deserialize_message(blob,typ);t=(stamp-start)*1e-9
 if name=='/utlidar/cloud':
  raw=point_cloud2.read_points(msg,field_names=('x','y','z'),skip_nans=False)
  points=np.stack([raw[a] for a in 'xyz'],axis=-1).reshape(-1,3) if getattr(raw.dtype,'names',None) else np.asarray(list(raw),dtype=np.float32).reshape(-1,3)
  valid=np.isfinite(points).all(1);points=points[valid]
  step=len(clouds);path=OUT/'clouds'/f'{step:05d}.npy';np.save(path,points.astype(np.float32));clouds.append([step,t,header(msg),len(points),int((~valid).sum())]);frames[step]=msg.header.frame_id
 elif name in ['/handstand/pointlio/odom','/utlidar/robot_odom']:
  row=[len(tables.setdefault(name,[])),t,header(msg),* [getattr(msg.pose.pose.position,a) for a in 'xyz'],*[getattr(msg.pose.pose.orientation,a) for a in 'xyzw'],*[getattr(msg.twist.twist.linear,a) for a in 'xyz'],*[getattr(msg.twist.twist.angular,a) for a in 'xyz']];tables[name].append(row);frames[name]={'parent':msg.header.frame_id,'child':msg.child_frame_id}
 elif name=='/utlidar/imu':
  tables.setdefault(name,[]).append([len(tables.get(name,[])),t,header(msg),*[getattr(msg.angular_velocity,a) for a in 'xyz'],*[getattr(msg.linear_acceleration,a) for a in 'xyz'],*[getattr(msg.orientation,a) for a in 'xyzw'],msg.orientation_covariance[0]]);frames[name]=msg.header.frame_id
 elif name=='/wirelesscontroller':tables.setdefault(name,[]).append([len(tables.get(name,[])),t,*[getattr(msg,a) for a in ['lx','ly','rx','ry','keys']]])
def write(slug,columns,rows):
 with (OUT/(slug+'.csv')).open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['env_id','episode_id',*columns]);w.writerows([0,0,*r] for r in rows)
write('lidar',['step','time_s','sensor/header_time','sensor/point_count','sensor/nonfinite_removed'],clouds)
for topic,rows in tables.items():
 if topic.endswith('/odom') or topic.endswith('/robot_odom'):cols=['step','time_s','sensor/header_time',*[f'odom/position_{a}' for a in 'xyz'],*[f'odom/q{a}' for a in 'xyzw'],*[f'odom/body_v{a}' for a in 'xyz'],*[f'odom/body_w{a}' for a in 'xyz']]
 elif topic.endswith('/imu'):cols=['step','time_s','sensor/header_time',*[f'imu/w{a}' for a in 'xyz'],*[f'imu/a{a}' for a in 'xyz'],*[f'imu/q{a}' for a in 'xyzw'],'imu/orientation_covariance_0']
 else:cols=['step','time_s','command/lx','command/ly','command/rx','command/ry','command/keys']
 write(topic.strip('/').replace('/','_'),cols,rows)
summary={'source':str(BAG),'sha256':hashlib.sha256(BAG.read_bytes()).hexdigest(),'duration_s':(conn.execute('SELECT max(timestamp) FROM messages').fetchone()[0]-start)*1e-9,'clock':'original_rosbag_receipt_time_ns; header stamps separately preserved','cloud_frames':len(clouds),'cloud_frames_by_index':frames,'topics':{name:{'rows':len(rows),'file':name.strip('/').replace('/','_')+'.csv'} for name,rows in tables.items()},'association':'separate historical sensor/odometry trial, not synchronized to position-hold CSV or fresh simulation','node_started':False}
(OUT/'EXTRACT.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2));print('EXTRACT',len(clouds),'clouds',[(k,len(v)) for k,v in tables.items()],flush=True)
