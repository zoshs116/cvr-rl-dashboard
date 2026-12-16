"""Isolated ROS2 loopback using stored simulation values, never a robot command.

MUST run with ROS_LOCALHOST_ONLY=1 and ROS_DOMAIN_ID=231.
The publisher exists only in this test tool, not in collector.ros2_live.
"""
import os,sys,json,time,csv,subprocess,signal,urllib.request,urllib.parse
from pathlib import Path
if os.environ.get('ROS_LOCALHOST_ONLY')!='1' or os.environ.get('ROS_DOMAIN_ID')!='231':raise SystemExit('This test requires localhost-only isolated ROS domain231.')
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import rclpy
from rclpy.node import Node
from unitree_go.msg import LowState
from sensor_msgs.msg import CompressedImage,PointCloud2,PointField
from sensor_msgs_py import point_cloud2
from std_msgs.msg import Header
import numpy as np
base='http://127.0.0.1:8765/api';sid=None;receiver=None;node=None;report={'scope':'ROS2 localhost/domain231 transport check with recorded simulation values; no physical Go2','read_only_receiver':True}
def request(path,body=None,method=None):
 req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,method=method or ('POST' if body is not None else 'GET'),headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=20) as r:return json.load(r)
try:
 config=request('/live-sources',{'policy_id':'8d619640cc193b9110cb','reference_run_id':'31108f87ed756a83d4e3','label':'검증V17 ROS2 loopback','source_type':'recorded_transport_test','mapping_confirmed':True,'topics':{'lowstate':'/cvr_test_v17/lowstate','image':'/cvr_test_v17/image','points':'/cvr_test_v17/points'}});sid=config['id']
 with (ROOT/'data/sessions/single-drop-v11-success/trace.csv').open() as f:rows=list(csv.DictReader(f))
 rclpy.init();node=Node('cvr_v17_fixture_local_only');state_pub=node.create_publisher(LowState,config['topics']['lowstate'],10);image_pub=node.create_publisher(CompressedImage,config['topics']['image'],10);points_pub=node.create_publisher(PointCloud2,config['topics']['points'],10)
 log=(ROOT/'artifacts/v17-ros2-receiver.log').open('w');receiver=subprocess.Popen([sys.executable,'-m','collector.ros2_live','--source',sid],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
 image_data=(ROOT/'artifacts/v17-camera-source.png').read_bytes();sensor_file=ROOT/'data/sessions/single-drop-v11-success/height_input/0000.npz'
 with np.load(sensor_file) as z:points=z['world_xyz'].reshape(-1,3).astype(np.float32)
 started=time.monotonic();published=0
 while time.monotonic()-started<10:
  row=rows[published%len(rows)];msg=LowState();msg.tick=int(float(row['time_s'])*1000)
  for i,name in enumerate(config['motor_order']):
   msg.motor_state[i].q=float(row['joint/'+name+'/position']);msg.motor_state[i].dq=float(row['joint/'+name+'/velocity']);msg.motor_state[i].tau_est=float(row['joint/'+name+'/torque'])
  msg.imu_state.quaternion=[float(row['base/q'+a]) for a in ['w','x','y','z']];state_pub.publish(msg)
  if published%4==0:
   header=Header();header.frame_id='recorded_test_world';header.stamp=node.get_clock().now().to_msg();cloud=point_cloud2.create_cloud_xyz32(header,points.tolist());points_pub.publish(cloud)
   im=CompressedImage();im.header=header;im.format='png';im.data=image_data;image_pub.publish(im)
  rclpy.spin_once(node,timeout_sec=.005);published+=1;time.sleep(.045)
 time.sleep(1);status=request('/live-sources/'+sid);snapshot=request('/live-sources/'+sid+'/buffer')['snapshot'];frames=snapshot['frames']
 assert len(frames)>10,status
 assert any('joint/FR_hip_joint/position' in f['signals'] for f in frames)
 assert status['status']['streams'].get('image') and status['status']['streams'].get('points'),status
 expected=[float(row['joint/FR_hip_joint/position']) for row in rows];value=frames[-1]['signals']['joint/FR_hip_joint/position'];error=min(abs(value-x) for x in expected);assert error<1e-6,error
 assert frames[-1]['clock_id']=='unitree_tick_ms' and status['status']['streams']['image']['clock_id']=='ros_header'
 report.update(status='passed',published=published,received_frames=len(frames),streams=list(status['status']['streams']),joint_value_max_check_error=error,counts=status['status']['counts'])
except Exception as exc:report.update(status='failed',error=str(exc));raise
finally:
 if receiver:
  receiver.send_signal(signal.SIGINT)
  try:receiver.wait(timeout=8)
  except subprocess.TimeoutExpired:receiver.terminate();receiver.wait(timeout=3)
  log.close()
 if node:node.destroy_node()
 if rclpy.ok():rclpy.shutdown()
 if sid:request('/live-sources/'+sid,method='DELETE')
 (ROOT/'artifacts/v17-ros2-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False))
