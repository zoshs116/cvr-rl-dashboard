"""Short read-only alignment snapshot. No publishers or motion clients."""
import time,json
from pathlib import Path
import rclpy
from rclpy.qos import qos_profile_sensor_data,QoSProfile,DurabilityPolicy,ReliabilityPolicy
from unitree_go.msg import LowState
from nav_msgs.msg import Odometry
from sensor_msgs.msg import PointCloud2
from tf2_msgs.msg import TFMessage
rclpy.init();node=rclpy.create_node('cvr_go2_readonly_alignment');data={'counts':{},'samples':{},'tf_static':[]};subs=[]
def callback(kind):
 def receive(msg):
  data['counts'][kind]=data['counts'].get(kind,0)+1
  if kind=='lowstate':row={'tick':msg.tick,'q':[float(m.q) for m in msg.motor_state[:12]],'quaternion_wxyz':[float(v) for v in msg.imu_state.quaternion],'gyro':[float(v) for v in msg.imu_state.gyroscope]}
  elif kind=='odom':row={'position':[getattr(msg.pose.pose.position,a) for a in 'xyz'],'quaternion_xyzw':[getattr(msg.pose.pose.orientation,a) for a in 'xyzw'],'frame':msg.header.frame_id,'child':msg.child_frame_id,'stamp':msg.header.stamp.sec+msg.header.stamp.nanosec*1e-9}
  elif kind=='points':row={'frame':msg.header.frame_id,'points':msg.width*msg.height,'bytes':len(msg.data),'fields':[{'name':f.name,'datatype':f.datatype} for f in msg.fields]}
  else:
   for t in msg.transforms:data['tf_static'].append({'parent':t.header.frame_id,'child':t.child_frame_id,'translation':[getattr(t.transform.translation,a) for a in 'xyz'],'quaternion_xyzw':[getattr(t.transform.rotation,a) for a in 'xyzw']})
   return
  data['samples'][kind]=row
 return receive
try:
 for topic,typ,kind in [('/lowstate',LowState,'lowstate'),('/handstand/pointlio/odom',Odometry,'odom'),('/utlidar/cloud',PointCloud2,'points')]:subs.append(node.create_subscription(typ,topic,callback(kind),qos_profile_sensor_data))
 qos=QoSProfile(depth=10,durability=DurabilityPolicy.TRANSIENT_LOCAL,reliability=ReliabilityPolicy.RELIABLE);subs.append(node.create_subscription(TFMessage,'/handstand/pointlio/tf_static',callback('tf_static'),qos))
 start=time.monotonic()
 while time.monotonic()-start<4:rclpy.spin_once(node,timeout_sec=.05)
 data.update(sample_seconds=time.monotonic()-start,read_only=True)
 output=Path(__file__).resolve().parents[1]/'artifacts/go2-v54-live-snapshot.json';output.write_text(json.dumps(data,indent=2,default=float));print(json.dumps(data,default=float))
finally:node.destroy_node();rclpy.shutdown()
