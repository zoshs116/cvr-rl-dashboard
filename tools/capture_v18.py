"""Fresh V5.4 actor rollout, production managers, oracle pose explicitly labelled."""
from pathlib import Path
import os,sys,time,json,importlib.util,argparse
import numpy as np
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/v54-flat-v18';BUNDLE=ROOT/'data/policies/go2-v54-pointlio-19098'
p=argparse.ArgumentParser();p.add_argument('--seconds',type=float,default=32);p.add_argument('--slug',default='flat32');args=p.parse_args();folder=OUT/args.slug;folder.mkdir(exist_ok=False)
for key in list(os.environ):
 if key.startswith(('GO2_GAP_','GO2_COMMAND_','GO2_NATIVE_','GO2_RESPONSE_','GO2_POLICY_')):os.environ.pop(key)
spec=importlib.util.spec_from_file_location('v18_flat_capture',OUT/'v18_flat_capture.so');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
capture=mod.Capture(str(OUT/'scene/scene.xml'),str(OUT/'sim_deploy.yaml'),str(BUNDLE/'controller/config.yaml'),str(BUNDLE/'exported/policy.onnx'))
def command(t):
 return (.15,0,'前進') if 8<=t<13 else (-.15,0,'後退') if 13<=t<18 else (0,.3,'左旋回') if 18<=t<22 else (0,-.3,'右旋回') if 22<=t<26 else (0,0,'hold')
rows=[];rays=[];sensor_steps=[];start=time.monotonic()
for step in range(round(args.seconds/.02)+1):
 t=step*.02;vx,yaw,label=command(t);row=capture.sample(vx,yaw);row.update(command=[vx,0,yaw],time_s=t);rows.append(row)
 if step%10==0:rays.append(np.array(capture.rays(),copy=True));sensor_steps.append(step)
 if step%250==0:print('CAPTURE',step,'g=',row['imu'][0],'x=',row['mechanical'][0],'hold=',row['hold'][:3],flush=True)
 if step<round(args.seconds/.02):capture.advance()
 wait=start+(step+1)*.02-time.monotonic()
 if wait>0:time.sleep(wait)
data={k:np.asarray([r[k] for r in rows]) for k in rows[0]};np.savez_compressed(folder/'rollout.npz',**data)
sensor=folder/'raycast';sensor.mkdir()
for step,points in zip(sensor_steps,rays):np.save(sensor/f'{step:05d}.npy',points.astype(np.float32))
g=data['imu'][:,0];result={'rows':len(rows),'duration_s':args.seconds,'fps':50,'control_dt':.02,'physics_dt':.002,'max_gx':float(g.max()),'fraction_gx_above_0_6_after_3s':float((g[150:]>.6).mean()),'last_gx':float(g[-1]),'max_abs_xy_m':float(abs(data['mechanical'][:,:2]).max()),'sensor_steps':sensor_steps,'sensor_type':'display_only_simulation_environment_raycast_not_actor_input','position_source':'simulation_ground_truth_not_PointLIO','command_schedule':[[0,8,'진입·유지'],[8,13,'전진'],[13,18,'후진'],[18,22,'좌회전'],[22,26,'우회전'],[26,args.seconds,'정지·위치 보정']],'full_rollout':True,'no_real_robot':True}
(folder/'RESULT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False),flush=True)
