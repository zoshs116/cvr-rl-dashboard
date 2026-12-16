"""Frozen old/current policies on two actual 9cm drops with a wide landing.

All artifacts are app-owned. No training, live robot, or dashboard mutations.
Known terrain parameters are supplied to each existing inference path. Old
Python geometry guards follow the declared map; learned feature scales stay
unchanged. Every episode runs through the full horizon without a reset.
"""
import argparse
import inspect
import json
import linecache
import os
from pathlib import Path
import re
import sys
import time
import types
from xml.etree import ElementTree as ET

import numpy as np
import torch

APP=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(APP/'tools'))
from evaluate_handstand_versions import RESEARCH,OLD,NEW,EXPECTED,sha,write,clean_environment
sys.path.append('/home/hyeon/miniconda3/envs/env_isaaclab/lib/python3.11/site-packages')
OUT=APP/'data/studies/two-9cm-wide-20261113'
H=.09;DEPTH=.8;WIDTH=3.;STEPS=2;TICKS=1250
OFFSETS=[83723000,83724000]

def declare_map(node):
    if isinstance(node,dict):
        for k,v in list(node.items()):
            if k in ['drop_height','tread_depth','num_steps','required_steps']:
                node[k]={'drop_height':H,'tread_depth':DEPTH,'num_steps':STEPS,'required_steps':STEPS}[k]
            else:declare_map(v)
    elif isinstance(node,list):
        for item in node:declare_map(item)

def prepare():
    import yaml
    import mujoco
    from go2_current_tread_recovery import MAP
    OUT.mkdir(parents=True,exist_ok=True)
    dest=OUT/'map';dest.mkdir(exist_ok=True)
    cfg=yaml.safe_load((MAP/'actual_3_geometry_only.yaml').read_text());declare_map(cfg)
    (dest/'legacy.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
    archive=RESEARCH/'artifacts/go2_handstand_v54_stair_reference_model7895_2026-10-06'
    current=dest/'current';(current/'params').mkdir(parents=True,exist_ok=True)
    if not (current/'mujoco').exists():(current/'mujoco').symlink_to(archive/'mujoco',target_is_directory=True)
    cfg=yaml.safe_load((archive/'params/deploy.yaml').read_text());declare_map(cfg)
    (current/'params/deploy.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
    tree=ET.parse(MAP/'actual_3_tread.xml');root=tree.getroot();worlds=root.findall('worldbody')
    for world in worlds:
        for g in list(world.findall('geom')):world.remove(g)
    world=worlds[-1]
    ET.SubElement(world,'geom',name='final_floor',type='plane',pos=f'0 0 {-STEPS*H}',size='0 0 .05',friction='.4 .02 .01')
    ET.SubElement(world,'geom',name='upper_tread',type='box',pos='-1.75 0 -.20',size=f'2.25 {WIDTH/2} .20',friction='.4 .02 .01')
    ET.SubElement(world,'geom',name='stair_1',type='box',pos=f'{.5+DEPTH/2} 0 {-H-.2}',size=f'{DEPTH/2} {WIDTH/2} .2',friction='.4 .02 .01')
    root.set('model','Two 9cm drops,80cm tread,3m width,unbounded final flat')
    scene=dest/'scene.xml';tree.write(scene,encoding='utf-8',xml_declaration=True)
    m=mujoco.MjModel.from_xml_path(str(scene));d=mujoco.MjData(m);mujoco.mj_forward(m,d)
    samples=[(.2,0,0),(.49,0,0),(.51,0,-H),(1.29,0,-H),(1.31,0,-2*H),(2.5,0,-2*H),(.9,1.4,-H),(.9,-1.4,-H)]
    checks=[]
    for x,y,want in samples:
        hit=np.array([-1],np.int32)
        dist=mujoco.mj_ray(m,d,np.array([x,y,2.]),np.array([0.,0.,-1.]),np.array([1,0,0,0,0,0],np.uint8),1,-1,hit)
        actual=2.-dist;assert hit[0]>=0 and abs(actual-want)<1e-8,(x,y,actual,want)
        checks.append(dict(x=x,y=y,z=actual,expected=want))
    plan=dict(height_m=H,steps=STEPS,tread_m=DEPTH,width_m=WIDTH,edge_x=[.5,1.3],
        lower_floor='unbounded flat at -0.18m',friction=.4,physics_dt=.002,control_dt=.02,
        FixStand_s=3,policy_horizon_s=25,n_per_version=128,groups=[dict(n=64,offset=o)for o in OFFSETS],
        no_training=True,no_manual_push=True,no_reset_after_failure=True,
        policy_weights={v:{'path':str(p),'sha256':sha(p)}for v,p in [('ppo120',OLD),('source250',NEW)]},
        protocol='Actual ordered foot support on both9cm levels, front-support continuity, then1s final balance +2s retention. No required stop/relaunch/yaw score on first tread.',
        inference_map_contract='Both native deploy configs receive actual9cm,80cm,2drop parameters. Legacy auxiliary geometry guards aligned only; learned normalizers/caps/weights and original command logic retained.',
        backend_difference='old MuJoCo CPU3.3.6 float64; current official mjlab MuJoCo-Warp GPU float32',
        ray_checks=checks)
    write(OUT/'PLAN.json',plan)
    print('PREPARED',OUT,flush=True)

def widen_code(code):
    # Absolute second-tread positions and edge margins, never feature scales.
    mapping={'.875':1.315,'.885':1.325,'.89':1.33,'1.185':2.065,'1.195':2.075,'1.215':2.095,
             '.335':.775,'.355':.795,'.325':.765,'.375':.815}
    tokens='|'.join(re.escape(t)for t in sorted(mapping,key=len,reverse=True))
    code=re.sub(r'(?<![\w.])('+tokens+r')(?![\d.])',lambda m:repr(mapping[m.group(1)]),code)
    return re.sub(r'(?<![\d.])\.36(?=\s*\*)',repr(DEPTH),code)

def old_geometry():
    import evaluate_go2_height_transfer_insights as geo
    original=geo.clone_object;aligned=geo.u.h.aligned_event_class;captures=[]
    def clone(obj,replacements,overrides=None):
        ns=dict(vars(__import__(obj.__module__,fromlist=[obj.__name__])));ns.update(overrides or {})
        code=inspect.getsource(obj)
        for old,new in replacements:assert old in code;code=code.replace(old,new)
        code=widen_code(code);filename=f'<two-step-map-{obj.__module__}-{obj.__name__}>'
        linecache.cache[filename]=(len(code),None,code.splitlines(True),filename)
        exec(compile(code,filename,'exec'),ns);captures.append(dict(object=obj.__module__+'.'+obj.__name__,source=code))
        return ns[obj.__name__]
    def aligned_wide():
        cls,code=aligned();return cls,widen_code(code)
    geo.clone_object=clone;geo.u.h.aligned_event_class=aligned_wide
    try:classes=geo.geometry(H)
    finally:geo.clone_object=original;geo.u.h.aligned_event_class=aligned
    write(OUT/'LEGACY_GEOMETRY_PORT.json',dict(map_parameters_only=True,learned_feature_scales_unchanged=True,objects=captures))
    return classes

def legacy(a,out):
    import importlib.util
    from compare_go2_presentation120_event80 import PresentationRuntime,cpu_function
    from go2_current_tread_recovery import FIX,POLICY
    clean_environment();torch.set_num_threads(1)
    os.environ.update(GO2_RECOVERY_FULL_START='1',GO2_SINGLE_PHYSICAL_TREAD=str(DEPTH),GO2_SINGLE_HEIGHT=str(H))
    binary=APP/'data/studies/handstand-versions-20261113/native/bridge.so'
    spec=importlib.util.spec_from_file_location('go2_native_recovery_ppo_bridge',binary)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    b=module.Bridge(str(OUT/'map/scene.xml'),str(OUT/'map/legacy.yaml'),str(FIX),str(POLICY),a.n,a.offset,False)
    obs=b.reset().copy();s=b.recovery_measurements().copy();m=b.mechanical().copy()
    rt=PresentationRuntime(obs,s,m);classes=old_geometry()
    rt.o=classes.Observer(a.n);rt.p=classes.Process(a.n);rt.p.reset(np.arange(a.n),s)
    rt.rt.r=classes.Runtime(obs,s,m)
    rt.rt.r.prepare=types.MethodType(cpu_function(classes.Runtime.prepare),rt.rt.r)
    rt.rt.r.memory=classes.KnownStep(obs,s,m,'geometry');rt.rt.r.window=classes.Window(a.n,np.ones(a.n,bool))
    rt.rt.history=classes.History(a.n)
    b.deliberate_recording(True);data={k:[]for k in ['states','mechanical','obs','actions','grid_world','input_pose','grid_reference']};high=[]
    for t in range(a.ticks+1):
        packet=b.dashboard_telemetry()
        for k,v in dict(states=s,mechanical=m,obs=obs,**{k:packet[k]for k in ['grid_world','input_pose','grid_reference']}).items():data[k].append(v.copy())
        if t==a.ticks:break
        with torch.inference_mode():action=rt.command(obs,s,m,b.source_actions().copy(),np.ones(a.n,bool))
        data['actions'].append(action.copy());obs=b.step_course(action)['obs'].copy();s=b.recovery_measurements().copy();m=b.mechanical().copy()
        high.append(b.deliberate_substeps().copy());rt.p.update(s,m[:,[50,47]])
        if t%200==0:print('TWO_STEPS',a.version,a.offset,t,flush=True)
    data={k:np.asarray(v)for k,v in data.items()};data['high']=np.concatenate(high,1)
    write(out/'RUNTIME.json',dict(backend='native CPU',changed_cases=rt.changed_cases,scene=str(OUT/'map/scene.xml'),
        config=str(OUT/'map/legacy.yaml'),weights_preserved=True,geometry_port=str(OUT/'LEGACY_GEOMETRY_PORT.json')))
    return data

def current(a,out):
    import mujoco
    import warp as wp
    from tensordict import TensorDict
    from mjlab.envs import ManagerBasedRlEnv
    from go2_mjlab_support_context_v21 import environment
    from work_go2_mjlab_space_v27 import actor_from
    from evaluate_source250_historical_stairs import clear_slot,exact_contact
    import go2_mjlab_isaac_task as port
    import go2_mjlab_height_task as heights
    import go2_mjlab_one_step_maps as maps
    import go2_mjlab_passive_telemetry as telemetry
    clean_environment();torch.set_num_threads(4);maps.DEPTH=DEPTH;maps.STEPS=STEPS
    port.ARCHIVE=OUT/'map/current';original_spec=port.archived_spec;warm_original=port.warm_states
    original_assign=heights.HeightResidualAction.assign_heights;original_update=telemetry.PassiveTelemetry.update;holder={}
    def shape(h):
        # make_port_cfg's scene closure carries its nominal7cm default even
        # when per-world evaluation heights are9cm. Build EVERY surface from
        # the declared physical height, not that nominal closure argument.
        spec=original_spec(H);spec.geom('lower_floor').pos[2]=-STEPS*H;spec.geom('upper_tread').size[1]=WIDTH/2
        spec.worldbody.add_geom(name='stair_1',type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[.5+DEPTH/2,0,-H-.2],size=[DEPTH/2,WIDTH/2,.2],friction=[.4,.02,.01])
        return spec
    def assign(term,ids):
        original_assign(term,ids);ix=torch.as_tensor(ids,device=term._env.device);z=-STEPS*term.heights[ix]
        term._env.sim.model.geom_pos[ix,term.lower_geom,2]=z;term._env.sim.data.geom_xpos[ix,term.lower_geom,2]=z
    def warm(model,n,seed,native_initials=False):return warm_original(model,n,a.offset,True)
    def update(rec,dt):
        original_update(rec,dt);env=holder.get('env')
        if rec.term is None or env is None:return
        if not hasattr(rec,'exact'):rec.exact=wp.zeros((a.n,10,14),dtype=wp.float64,device=rec.device)
        slot=(rec.index-1)%10;d=env.sim.wp_data;model=env.sim.wp_model
        wp.launch(clear_slot,dim=(a.n,14),inputs=[slot,rec.exact],device=rec.device)
        wp.launch(exact_contact,dim=d.contact.geom.shape[0],inputs=[model.opt.cone,d.contact.frame,d.contact.friction,
            d.contact.dim,d.contact.efc_address,d.contact.worldid,d.contact.geom,d.efc.force,d.njmax,d.nacon,
            model.geom_bodyid,rec.geoms,rec.base,slot,rec.exact],device=rec.device)
    port.archived_spec=shape;port.warm_states=warm;heights.HeightResidualAction.assign_heights=assign
    heights.HeightRecoveryMonitor=lambda n,h:maps.MapRecoveryMonitor(n,h,'stairs');telemetry.PassiveTelemetry.update=update
    cfg=environment(a.n,enabled=False,seed=0,evaluation_heights=tuple([H]*a.n))
    cfg.actions['isaac_residual'].height=H
    cfg.terminations.pop('physical_task_terminal');cfg.episode_length_s=25.1
    class SafeEnv(ManagerBasedRlEnv):
        @torch.inference_mode()
        def reset(self,*args,**kw):return super().reset(*args,**kw)
        @torch.inference_mode()
        def step(self,action):return super().step(action)
    env=SafeEnv(cfg,'cuda:0');holder['env']=env;term=env.action_manager.get_term('isaac_residual');rec=env.scene['passive_intervals']
    core=term.monitor.core;core.h=np.pad(core.h,((0,0),(0,1500),(0,0)));core.s=np.pad(core.s,((0,0),(0,150),(0,0)))
    try:
        obs,_=env.reset()
        model=env.sim.mj_model;test=mujoco.MjData(model);mujoco.mj_forward(model,test);rays=[]
        for x,y,want in [(.49,0,0),(.51,0,-H),(1.29,0,-H),(1.31,0,-2*H),(2.5,0,-2*H),(.9,1.4,-H)]:
            hit=np.array([-1],np.int32)
            dist=mujoco.mj_ray(model,test,np.array([x,y,2.]),np.array([0.,0.,-1.]),np.array([1,0,0,0,0,0],np.uint8),1,-1,hit)
            z=2.-dist;assert hit[0]>=0 and abs(z-want)<1e-8,(x,y,z,want)
            rays.append(dict(x=x,y=y,surface_z=float(z),expected=want))
        mid=port.suffix_id(model,'geom','stair_1')
        assert torch.allclose(env.sim.data.geom_xpos[:,mid,2],torch.full((a.n,),-H-.2,device=env.device),atol=1e-6)
        assert torch.allclose(env.sim.data.geom_xpos[:,term.lower_geom,2],torch.full((a.n,),-2*H,device=env.device),atol=1e-6)
        write(out/'GEOMETRY_VERIFIED_BEFORE_ROLLOUT.json',dict(rays=rays,gpu_world_surfaces_match=True))
        actor=actor_from(obs,env.device);actor.load_state_dict(torch.load(NEW,map_location=env.device,weights_only=False)['actor_state_dict'],strict=True)
        actor.eval().requires_grad_(False);term.prefix_module=actor.frozen_pre;frozen={k:v.cpu().clone()for k,v in actor.state_dict().items()}
        mujoco.mj_saveModel(env.sim.mj_model,str(out/'physics.mjb'))
        d={k:[]for k in ['qpos','qvel','obs','residual_obs','input_packet','actions','target','command_gain']};high=[];forces=[]
        with torch.inference_mode():
            for t in range(a.ticks+1):
                vals=dict(qpos=env.sim.data.qpos.cpu().numpy(),qvel=env.sim.data.qvel.cpu().numpy(),obs=term.current_obs.cpu().numpy(),
                    residual_obs=obs['actor'].cpu().numpy(),input_packet=term.last_input,target=term.target.cpu().numpy(),command_gain=term.c2_gain.cpu().numpy())
                for k,v in vals.items():d[k].append(v.copy())
                if t==a.ticks:break
                action=actor(TensorDict(obs,batch_size=[a.n]));d['actions'].append(action.cpu().numpy().copy());obs,*_=env.step(action)
                high.append(rec.values.cpu().numpy().copy());forces.append(wp.to_torch(rec.exact).cpu().numpy().copy())
                if t%200==0:print('TWO_STEPS',a.version,a.offset,t,flush=True)
        d={k:np.asarray(v)for k,v in d.items()};d['high']=np.concatenate(high,1);d['forces']=np.concatenate(forces,1)
        assert all(torch.equal(v,actor.state_dict()[k].cpu())for k,v in frozen.items())
        write(out/'RUNTIME.json',dict(backend='mjlab MuJoCo-Warp GPU',joint_names=port.SDK_JOINTS,qpos_addresses=term.qs,qvel_addresses=term.vs,
            config=str(term.frontend_config),weights_preserved=True,C2_command_unchanged=True))
        return d
    finally:term.frontend.close();env.close()

def run(a):
    source=OLD if a.version=='ppo120' else NEW;assert sha(source)==EXPECTED[a.version]
    out=OUT/('technical' if a.technical else 'evaluation')/f'{a.version}_{a.offset}'
    out.mkdir(parents=True,exist_ok=False);start=time.monotonic()
    write(out/'PLAN.json',dict(**vars(a),source=str(source),source_sha256=sha(source),study_plan_sha256=sha(OUT/'PLAN.json')))
    data=legacy(a,out)if a.version=='ppo120'else current(a,out)
    np.savez_compressed(out/'TRACE.npz',**data)
    write(out/'COMPLETED.json',dict(seconds=time.monotonic()-start,n=a.n,weights_unchanged=sha(source)==EXPECTED[a.version]))
    print('COMPLETED',str(out),time.monotonic()-start,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--prepare',action='store_true');p.add_argument('--version',choices=['ppo120','source250'])
    p.add_argument('--offset',type=int,default=83722000);p.add_argument('--n',type=int,default=64);p.add_argument('--ticks',type=int,default=TICKS);p.add_argument('--technical',action='store_true')
    a=p.parse_args();prepare()if a.prepare else run(a)
