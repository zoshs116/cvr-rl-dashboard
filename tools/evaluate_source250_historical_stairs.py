"""Frozen source250 on the historical 7cm/36cm three-step task and scorer.

No training, no dashboard mutation, no controller/MCF/hardware connection.
The original current-runtime input/command rules remain unchanged. Only the
physical terrain and its clearance diagnostic change to the historical map.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import types

import numpy as np
import torch
import warp as wp
from mujoco_warp._src.support import contact_force_fn
from mujoco_warp._src.types import vec5

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from evaluate_handstand_versions import RESEARCH,NEW,EXPECTED,sha,write,clean_environment
sys.path.append('/home/hyeon/miniconda3/envs/env_isaaclab/lib/python3.11/site-packages')
OUT=ROOT/'data/studies/source250-historical-stairs-20261113'

@wp.kernel
def clear_slot(slot:int,out:wp.array3d(dtype=wp.float64)):
    w,k=wp.tid();out[w,slot,k]=wp.float64(0.)

@wp.kernel
def exact_contact(cone:int,frame:wp.array(dtype=wp.mat33),friction:wp.array(dtype=vec5),
    dim:wp.array(dtype=int),address:wp.array2d(dtype=int),world:wp.array(dtype=int),
    geom:wp.array(dtype=wp.vec2i),efc:wp.array2d(dtype=float),njmax:int,nacon:wp.array(dtype=int),
    bodies:wp.array(dtype=int),feet:wp.array(dtype=int),base:int,slot:int,out:wp.array3d(dtype=wp.float64)):
    ci=wp.tid()
    if ci>=nacon[0]:return
    w=world[ci];g=geom[ci];leg=int(-1)
    if w<0:return
    for j in range(4):
        if g[0]==feet[j] or g[1]==feet[j]:leg=j
    f=contact_force_fn(cone,frame,friction,dim,address,efc,njmax,nacon,w,ci,False)
    fw=contact_force_fn(cone,frame,friction,dim,address,efc,njmax,nacon,w,ci,True)
    horizontal=wp.abs(frame[ci][0,2])>.8
    if leg>=0:
        wp.atomic_add(out,w,slot,10+leg,wp.float64(wp.abs(f[0])))
        if horizontal:
            wp.atomic_add(out,w,slot,4+leg,wp.float64(wp.abs(f[0])))
            other=g[1]
            sign=float(-1.)
            if g[1]==feet[leg]:other=g[0];sign=1.
            if bodies[other]==0:wp.atomic_add(out,w,slot,leg,wp.float64(sign*fw[2]))
    elif (bodies[g[0]]==0)!=(bodies[g[1]]==0):
        wp.atomic_add(out,w,slot,9,wp.float64(wp.abs(f[0])))
        body=bodies[g[0]]
        if body==0:body=bodies[g[1]]
        if body==base and horizontal:wp.atomic_add(out,w,slot,8,wp.float64(wp.abs(fw[2])))

def rotate(q,v):
    t=2*np.cross(q[...,1:],v)
    return v+q[...,:1]*t+np.cross(q[...,1:],t)

def diagnostic(high,packet,forces,ledger):
    """Same cached articulation packet + actual solved contacts as old99 ABI."""
    from go2_mjlab_one_step_maps import map_adapt_trace
    count,n=packet.shape[:2];states=[];feet_y=[]
    for i in range(n):
        h=high[i].copy();h[:,91]=forces[i,:,8]
        h[:,94:96]=forces[i,:,6:8]
        s,m=map_adapt_trace(h,ledger[:,i],.07,'stairs')
        # Native stats use cached IMU/articulation data, not new estimates or
        # the geometric foot centers as substitutes for the separate FK gate.
        inputs=packet[1:,i];q=inputs[:,24:28];p=inputs[:,28:31];gyro=inputs[:,34:37]
        gravity=rotate(np.c_[q[:,:1],-q[:,1:]],np.broadcast_to(np.array([0.,0.,-1.],np.float32),(len(q),3)))
        w,x,y,z=q.T
        s[:,3:5]=p[:,:2];s[:,5:7]=inputs[:,31:33]
        s[:,7]=np.arctan2(-2*(x*y-w*z),1-2*(x*x+z*z));s[:,8]=rotate(q,gyro)[:,2]
        s[:,9]=np.linalg.norm(gyro,axis=1);s[:,10]=gravity[:,0]
        s[:,11]=np.linalg.norm(gravity-np.array([.7288,0,-.6848],np.float32),axis=1)
        qn=q/np.linalg.norm(q,axis=1,keepdims=True)
        for foot,sdk,side in [(0,3,1),(1,0,-1)]:
            a,t,c=inputs[:,sdk:sdk+3].T
            xx=-.213*np.sin(t)-.002*np.cos(t+c)-.213*np.sin(t+c)
            zz=-.213*np.cos(t)+.002*np.sin(t+c)-.213*np.cos(t+c)
            local=np.c_[xx+.1934,side*.0465+side*.0955*np.cos(a)-zz*np.sin(a),side*.0955*np.sin(a)+zz*np.cos(a)]
            world=p+rotate(qn,local.astype(np.float32))
            s[:,12+foot]=world[:,0];s[:,14+foot]=world[:,2]
        f=forces[i].reshape(-1,10,14)[:,-1]
        s[:,16:18]=f[:,[5,4]];s[:,41:43]=f[:,[1,0]]
        s[:,45:47]=f[:,[11,10]];s[:,28]=f[:,8];s[:,30:32]=f[:,[7,6]]
        s[:,38]=gravity[:,2];s[:,47:59]=inputs[:,:12];s[:,59:71]=inputs[:,12:24]
        # Same initial boundary at3 s; no time or synthetic contacts invented.
        initial=s[0].copy();initial[40]=3.;initial[3:5]=packet[0,i,28:30]
        initial[5:7]=packet[0,i,31:33];initial[16:18]=0.;initial[41:43]=0.;initial[36]=0.
        # Initial foot/pose guards cannot latch within zero elapsed time;
        # all metric integration starts at the first recorded20ms interval.
        states.append(np.vstack([initial,s]));feet_y.append(np.vstack([m[0,[50,47]],m[:,[50,47]]]))
    return np.stack(states,1),np.stack(feet_y,1)

def golden():
    from compare_go2_macro7_recovery import replay
    source=RESEARCH/'logs/insights_height_transfer_20261016/h07/n128/TRACE.npz'
    with np.load(source) as z:
        e,seq,*_=replay(z['states'][:,:128],z['foot_y'][:,:128])
    assert int(e.recovered[:,0].sum())==70 and int(seq[:,0].sum())==52
    return dict(source=str(source),sha256=sha(source),n=128,recovery=70,recovery_departure=52,
                historical_scorer_exactly_reproduced=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--offset',type=int,required=True);p.add_argument('--n',type=int,default=64)
    p.add_argument('--ticks',type=int,default=1250);p.add_argument('--technical',action='store_true');a=p.parse_args()
    clean_environment();torch.set_num_threads(4)
    from tensordict import TensorDict
    from mjlab.envs import ManagerBasedRlEnv
    from go2_mjlab_support_context_v21 import environment
    from work_go2_mjlab_space_v27 import actor_from
    from compare_go2_macro7_recovery import replay
    import go2_mjlab_isaac_task as port
    import go2_mjlab_height_task as height_task
    import go2_mjlab_one_step_maps as maps
    import go2_mjlab_passive_telemetry as telemetry
    maps.DEPTH=.36
    out=OUT/('technical' if a.technical else 'evaluation')/f'n{a.n}_{a.offset}'
    out.mkdir(parents=True,exist_ok=False);assert sha(NEW)==EXPECTED['source250']
    baseline=golden();write(out/'PLAN.json',dict(**vars(a),source=str(NEW),source_sha256=sha(NEW),
        historical=baseline,height_m=.07,tread_m=.36,steps=3,edge_x=.5,width_m=1.5,
        physics_dt=.002,control_dt=.02,FixStand_s=3,maximum_policy_s=25,
        input_and_command_contract='unchanged source250: legacy2step36cm analytic grid and C2 support command adjustment',
        score='unchanged Aligned + SequenceLedger, actual signed vertical solver forces + separate cached-packet FK',
        backend_difference='historical CPU MuJoCo3.3.6 float64 vs current mjlab MuJoCo-Warp float32',
        optimizer_updates=0,policy_changes=False))
    original_spec=port.archived_spec;original_warm=port.warm_states;original_assign=height_task.HeightResidualAction.assign_heights
    def stairs(h):
        model=original_spec(h);model.geom('lower_floor').pos[2]=-3*h
        import mujoco
        for level in [1,2]:model.worldbody.add_geom(name=f'lower_tread_{level}',type=mujoco.mjtGeom.mjGEOM_BOX,
            pos=[.5+(level-.5)*.36,0,-level*h-.1],size=[.18,.75,.1],friction=[.4,.02,.01])
        return model
    def assign(term,ids):
        original_assign(term,ids)
        ids_t=torch.as_tensor(ids,device=term._env.device);z=-3*term.heights[ids_t]
        term._env.sim.model.geom_pos[ids_t,term.lower_geom,2]=z
        term._env.sim.data.geom_xpos[ids_t,term.lower_geom,2]=z
    def warm(model,n,seed,native_initials=False):return original_warm(model,n,a.offset,True)
    original_update=telemetry.PassiveTelemetry.update;holder={}
    def update(rec,dt):
        original_update(rec,dt)
        if rec.term is None:return
        env=holder.get('env')
        if env is None:return
        if not hasattr(rec,'exact'):
            rec.exact=wp.zeros((a.n,10,14),dtype=wp.float64,device=rec.device)
        slot=(rec.index-1)%10;d=env.sim.wp_data;model=env.sim.wp_model
        wp.launch(clear_slot,dim=(a.n,14),inputs=[slot,rec.exact],device=rec.device)
        wp.launch(exact_contact,dim=d.contact.geom.shape[0],inputs=[model.opt.cone,d.contact.frame,
            d.contact.friction,d.contact.dim,d.contact.efc_address,d.contact.worldid,d.contact.geom,
            d.efc.force,d.njmax,d.nacon,model.geom_bodyid,rec.geoms,rec.base,slot,rec.exact],device=rec.device)
    port.archived_spec=stairs;port.warm_states=warm;height_task.HeightResidualAction.assign_heights=assign
    height_task.HeightRecoveryMonitor=lambda n,h:maps.MapRecoveryMonitor(n,h,'stairs')
    telemetry.PassiveTelemetry.update=update
    cfg=environment(a.n,enabled=False,seed=0,evaluation_heights=tuple([.07]*a.n))
    cfg.terminations.pop('physical_task_terminal');cfg.episode_length_s=25.1
    class SafeEnv(ManagerBasedRlEnv):
        @torch.inference_mode()
        def reset(self,*args,**kw):return super().reset(*args,**kw)
        @torch.inference_mode()
        def step(self,action):return super().step(action)
    env=SafeEnv(cfg,'cuda:0');holder['env']=env
    term=env.action_manager.get_term('isaac_residual');rec=env.scene['passive_intervals']
    core=term.monitor.core
    core.h=np.pad(core.h,((0,0),(0,1500),(0,0)));core.s=np.pad(core.s,((0,0),(0,150),(0,0)))
    try:
        obs,_=env.reset();actor=actor_from(obs,env.device)
        actor.load_state_dict(torch.load(NEW,map_location=env.device,weights_only=False)['actor_state_dict'],strict=True)
        actor.eval().requires_grad_(False);term.prefix_module=actor.frozen_pre
        frozen={k:v.cpu().clone()for k,v in actor.state_dict().items()}
        initial_q=env.sim.data.qpos.cpu().numpy().copy();packets=[term.last_input.copy()]
        high=[];forces=[];ledgers=[];qpos=[initial_q];actions=[];start=time.monotonic()
        with torch.inference_mode():
            for tick in range(a.ticks):
                action=actor(TensorDict(obs,batch_size=[a.n]));obs,*_=env.step(action)
                packets.append(term.last_input.copy());high.append(rec.values.cpu().numpy().copy())
                forces.append(wp.to_torch(rec.exact).cpu().numpy().copy());ledgers.append(term.ledger.copy())
                qpos.append(env.sim.data.qpos.cpu().numpy().copy());actions.append(action.cpu().numpy().copy())
                if tick%200==0:print('STAIRS_EVAL',a.offset,tick,'/',a.ticks,flush=True)
        h=np.concatenate(high,1);f=np.concatenate(forces,1);packet=np.asarray(packets);ledger=np.asarray(ledgers)
        states,ys=diagnostic(h,packet,f,ledger);e,seq,*_=replay(states,ys)
        assert all(torch.equal(v,actor.state_dict()[k].cpu())for k,v in frozen.items())
        np.savez_compressed(out/'TRACE.npz',states=states,foot_y=ys,high=h,forces=f,input_packet=packet,
            ledger=ledger,qpos=qpos,actions=actions,initial_q=initial_q,sequence=seq)
        result=dict(n=a.n,offset=a.offset,source_sha256=sha(NEW),historical=baseline,
            recovered=e.recovered.sum(0).tolist(),recovery_then_departure=seq.sum(0).tolist(),
            recovered_cases=e.recovered.tolist(),departure_cases=seq.tolist(),
            posture_lost=int(e.posture_lost.sum()),physical_falls=int(e.falls.sum()),
            first_entry_times=np.where(np.isfinite(e.entry_time[:,0]),e.entry_time[:,0],-1),
            first_recovery_times=np.where(np.isfinite(e.rec_time[:,0]),e.rec_time[:,0],-1),
            seconds=time.monotonic()-start,training_updates=0,technical_only=a.technical)
        write(out/'RESULT.json',result);assert sha(NEW)==EXPECTED['source250']
        write(out/'COMPLETED.json',dict(n=a.n,seconds=time.monotonic()-start));print('RESULT',json.dumps({k:result[k]for k in ['n','recovered','recovery_then_departure','seconds']}),flush=True)
    finally:term.frontend.close();env.close()

if __name__=='__main__':main()
