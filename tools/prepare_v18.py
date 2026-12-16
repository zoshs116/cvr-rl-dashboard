"""Copy frozen V5.4 assets and build an offline native capture; never run ROS/DDS."""
from pathlib import Path
import sys,json,shutil,subprocess,hashlib,xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.core import ROOT,DATA,read_config,digest
RESEARCH=Path('/home/hyeon/HandStand');OUT=DATA/'v54-flat-v18';BUNDLE=DATA/'policies/go2-v54-pointlio-19098';OUT.mkdir(parents=True,exist_ok=True)
manifest=read_config(RESEARCH/'artifacts/go2_handstand_v5_4_pointlio_hold_model19098_2026-09-12/MANIFEST.yaml')
base=RESEARCH/Path(manifest['learned_policy']['checkpoint']).parents[1]
for key in ['checkpoint','onnx']:assert digest(RESEARCH/manifest['learned_policy'][key])==manifest['learned_policy'][key+'_sha256']
if not BUNDLE.exists():shutil.copytree(base,BUNDLE)
shutil.copy2(RESEARCH/'artifacts/go2_handstand_v5_4_pointlio_hold_model19098_2026-09-12/MANIFEST.yaml',BUNDLE/'MANIFEST.yaml')
cal=BUNDLE/'calibration';cal.mkdir(exist_ok=True);shutil.copy2(RESEARCH/manifest['point_lio']['extrinsics'],cal/'go2_lidar.yaml')
# Copy the original active parameter block from the preserved script, not an unverified tmp stage.
text=(RESEARCH/'scripts/prepare_go2_handstand_real_position_hold_shadow_model19098.sh').read_text()
deploy=read_config(base/'params/deploy.yaml');deploy['external_position_hold']={**manifest['position_hold']['parameters'],'mode':'active','socket_path':'/tmp/go2_point_lio_position_hold.sock','imu_to_base_quaternion_xyzw':[0.86872575,-0.47912367,0.11199183,-0.05669134]}
import yaml
(BUNDLE/'params/deploy.yaml').write_text(yaml.safe_dump(deploy,sort_keys=False))
simdeploy={**deploy,'external_position_hold':{**deploy['external_position_hold'],'socket_path':'/tmp/cvr_v18_flat_oracle.sock'}}
(OUT/'sim_deploy.yaml').write_text(yaml.safe_dump(simdeploy,sort_keys=False))
scene=OUT/'scene';scene.mkdir(exist_ok=True);assets=Path('/home/hyeon/unitree_mujoco/unitree_robots/go2')
shutil.copytree(assets/'assets',scene/'assets',dirs_exist_ok=True);shutil.copy2(assets/'go2.xml',scene/'go2.xml')
xml=ET.Element('mujoco',model='CVR V5.4 flat offline capture');ET.SubElement(xml,'include',file='go2.xml');ET.SubElement(xml,'option',timestep='0.002')
visual=ET.SubElement(xml,'visual');ET.SubElement(visual,'headlight',diffuse='.7 .7 .7',ambient='.5 .5 .5',specular='0 0 0')
world=ET.SubElement(xml,'worldbody');ET.SubElement(world,'light',pos='0 0 3',dir='0 0 -1',directional='true');ET.SubElement(world,'geom',name='floor',type='plane',size='0 0 .05',rgba='.83 .86 .9 1',friction='.4 .02 .01')
key=ET.SubElement(xml,'keyframe');ET.SubElement(key,'key',name='handstand_start',qpos='0 0 .38 1 0 0 0 '+' '.join(['0 .8 -1.5']*4))
ET.ElementTree(xml).write(scene/'scene.xml',encoding='utf-8',xml_declaration=True)
build=json.loads((DATA/'final120-native/BUILD.json').read_text())['command'];cmd=[str(ROOT/'tools/v18_flat_capture.cpp') if v.endswith('/bridge.cpp') else str(OUT/'v18_flat_capture.so') if v.endswith('/bridge.so') else v for v in build]
subprocess.run(cmd,check=True);(OUT/'BUILD.json').write_text(json.dumps({'command':cmd,'code_sha256':digest(ROOT/'tools/v18_flat_capture.cpp'),'source_native':str(RESEARCH/'deploy/robots/go2/tools/go2_mujoco_headless_compare.cpp'),'sim_pose_source':'MuJoCo ground truth via isolated local socket, not Point-LIO','originals_modified':False},indent=2))
print(BUNDLE,OUT,flush=True)
