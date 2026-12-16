"""Verify actual saved root/joint transforms against MuJoCo FK; never mj_step."""
import sys,json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import mujoco as mj
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import Store,digest
s=Store();run=s.run('4d474b490e73c9460d49');robot=run['robot'];model=mj.MjModel.from_xml_path(run['replay']['scene']);data=mj.MjData(model)
with np.load(run['replay']['state'],allow_pickle=False) as archive:arrays={k:archive[k].copy() for k in archive.files}
xml=ET.parse(robot['urdf']);joints=xml.findall('./joint')
def rotation(axis,angle):
 axis=np.array(axis,dtype=float);axis/=np.linalg.norm(axis);x,y,z=axis;skew=np.array([[0,-z,y],[z,0,-x],[-y,x,0]]);return np.eye(3)+np.sin(angle)*skew+(1-np.cos(angle))*skew@skew
errors=[];feet=[]
for index in np.linspace(0,len(arrays['steps'])-1,31,dtype=int):
 q=arrays['root_wxyz'][index];data.qpos[:7]=q;angles=dict(zip(arrays['joint_names'].tolist(),arrays['positions'][index]))
 for name,value in angles.items():data.qpos[model.jnt_qposadr[mj.mj_name2id(model,mj.mjtObj.mjOBJ_JOINT,name)]]=value
 mj.mj_forward(model,data)
 root=np.eye(4);root[:3,3]=q[:3];flat=np.empty(9);mj.mju_quat2Mat(flat,q[3:7]);root[:3,:3]=flat.reshape(3,3);transforms={robot['root_link']:root}
 remaining=joints.copy()
 while remaining:
  progress=False
  for joint in remaining.copy():
   parent=joint.find('parent').get('link');child=joint.find('child').get('link')
   if parent not in transforms:continue
   origin=joint.find('origin');local=np.eye(4)
   if origin is not None:
    local[:3,3]=list(map(float,origin.get('xyz','0 0 0').split()));r,p,y=map(float,origin.get('rpy','0 0 0').split());local[:3,:3]=rotation([0,0,1],y)@rotation([0,1,0],p)@rotation([1,0,0],r)
   name=joint.get('name');motion=np.eye(4)
   if name in angles:
    axis=list(map(float,joint.find('axis').get('xyz').split()));motion[:3,:3]=rotation(axis,angles[name])
   transforms[child]=transforms[parent]@local@motion;remaining.remove(joint);progress=True
  if not progress:raise AssertionError('URDF hierarchy disconnected')
 for name in angles:
  joint=next(j for j in joints if j.get('name')==name);child=joint.find('child').get('link');mj_id=mj.mj_name2id(model,mj.mjtObj.mjOBJ_JOINT,name);body=model.jnt_bodyid[mj_id]
  errors.append(np.linalg.norm(transforms[child][:3,3]-data.xpos[body]))
 for leg in ['FL','FR']:
  frame=transforms[leg+'_foot'];contact=frame[:3,3]+frame[:3,:3]@np.array([-.002,0,0]);geom=mj.mj_name2id(model,mj.mjtObj.mjOBJ_GEOM,leg);feet.append(np.linalg.norm(contact-data.geom_xpos[geom]))
report={'recorded_pose_samples':31,'joint_origin_comparisons':len(errors),'joint_origin_max_error_m':max(errors),'foot_contact_center_max_error_m':max(feet),'contact_frame_offset_m':[-.002,0,0],'source_trace_sha256':run['metadata']['source_trace_sha256'],'model_sha256':s.policy(run['policy_id'])['model_source']['sha256'],'method':'recorded state → independent URDF FK vs MuJoCo mj_forward; no physics integration or policy execution'}
assert max(errors)<1e-7 and max(feet)<1e-7,report
out=Path(__file__).resolve().parents[1]/'artifacts/v3-alignment.json';out.write_text(json.dumps(report,indent=2));print(json.dumps(report))
