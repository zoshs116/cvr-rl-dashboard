"""Read-only gate/timing diagnosis. Predicate removal is NOT a new success rate."""
from pathlib import Path
import json
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
RESEARCH=Path('/home/hyeon/HandStand')
OUT=ROOT/'data/studies/source250-historical-stairs-20261113'
sys.path.insert(0,str(RESEARCH/'scripts/analysis'))
sys.path.append('/home/hyeon/miniconda3/envs/env_isaaclab/lib/python3.11/site-packages')
from compare_go2_macro7_recovery import replay
import go2_event_link as u


def longest(mask,dt):
    age=np.zeros(mask.shape[1]);best=age.copy()
    for ok,delta in zip(mask,dt):
        age=np.where(ok,age+delta,0.);best=np.maximum(age,best)
    return best


def quantile(values):
    values=np.asarray(values,float);values=values[np.isfinite(values)]
    return None if not len(values) else {'median':float(np.median(values)),
        'p10':float(np.quantile(values,.1)),'p90':float(np.quantile(values,.9)),'n':len(values)}


def first(mask):
    return np.where(mask.any(0),mask.argmax(0),-1)


def diagnose(states,foot_y,label):
    T,n=states.shape[:2];e,seq,pairs,exits=replay(states,foot_y)
    dt=np.diff(states[:,:,40],axis=0,prepend=states[:1,:,40])
    ledger=u.Aligned(n);ledger.reset(np.arange(n),states[0])
    groups={k:[] for k in ['support','planar_velocity','heading','orientation','angular_speed']}
    pair_state=[];posture=[]
    for t,s in enumerate(states):
        ledger.actual_foot_y=foot_y[t];ledger.update(s)
        x=s[:,32:34];z=s[:,34:36];bw=s[:,39];loads=s[:,41:43]
        viable=(s[:,10]>.65)&~ledger.falls&~ledger.posture_lost
        on=(x>.515)&(x<.855)&(abs(z+.048)<.025)&(s[:,16:18]>=5)&viable[:,None]
        native_on=(s[:,12:14]>.525)&(s[:,12:14]<.835)&(abs(s[:,14:16]+.048)<.02)
        on&=native_on&(abs(foot_y[t])<.5)
        loaded=on&(loads>=.1*bw[:,None]);pair=loaded.all(1)&(loads.sum(1)>=.55*bw)
        contacts=(ledger.touch_age[:,0]>=.04-1e-6).all(1)
        groups['support'].append(pair&contacts&~ledger.first_exit[:,0])
        groups['planar_velocity'].append((abs(s[:,5])<=.18)&(abs(s[:,6])<=.18))
        groups['heading'].append((abs(s[:,7])<=np.deg2rad(12))&(abs(s[:,8])<=.5)&(np.copysign(1.,s[:,7])*s[:,8]<=.2))
        groups['orientation'].append(s[:,11]<.5)
        groups['angular_speed'].append(s[:,9]<2.)
        pair_state.append(pair);posture.append(ledger.posture_lost.copy())
    groups={k:np.asarray(v) for k,v in groups.items()}
    allgood=np.logical_and.reduce(list(groups.values()))
    full=longest(allgood,dt)>=.1-1e-6
    assert np.array_equal(full,e.recovered[:,0]),'Gate reconstruction must reproduce original scorer'
    removals={}
    for omitted in ['planar_velocity','heading','orientation','angular_speed']:
        other=np.logical_and.reduce([v for k,v in groups.items() if k!=omitted])
        removals[omitted]={'qualifying_cases':int((longest(other,dt)>=.1-1e-6).sum()),
            'rescued_of_unrecovered':int(((longest(other,dt)>=.1-1e-6)&~full).sum())}
    support_only=longest(groups['support'],dt)>=.1-1e-6
    velocity_heading=np.logical_and.reduce([v for k,v in groups.items() if k not in ['planar_velocity','heading']])
    velocity_rotation=np.logical_and.reduce([v for k,v in groups.items() if k not in ['planar_velocity','heading','angular_speed']])
    pair_indices=first(pairs[:,:,0]);exit_indices=first(exits[:,:,0]);rec_indices=first(np.array([longest(allgood[:j+1],dt[:j+1])>=.1-1e-6 for j in range(T)])) if False else None
    rows=[];aligned=[]
    for i in range(n):
        j=int(pair_indices[i]);k=int(exit_indices[i]);time=states[:,i,40]
        if j<0:continue
        end=time[j]+.3;later=min(int(np.searchsorted(time,end-1e-7)),T-1)
        # Frozen historical episodes do not provide later physical motion.
        valid_later=time[later]>=end-1e-7
        leave=None if k<0 else states[k,i]
        row={'case':i,'first_pair_time_s':float(time[j]),'recovered':bool(full[i]),
            'exit_time_s':None if k<0 else float(time[k]),
            'pair_to_exit_s':None if k<0 else float(time[k]-time[j]),
            'exit_before_recovery':bool(k>=0 and (not full[i] or time[k]-3.<e.rec_time[i,0]-1e-7)),
            'exit_forward_guard':bool(k>=0 and (leave[32:34]>=.855).any()),
            'exit_downward_guard':bool(k>=0 and (leave[34:36]<-.073).any()),
            'pair_body_vx_mps':float(states[j,i,5]),
            'pair_max_foot_x_m':float(states[j,i,32:34].max()),
            'body_displacement_300ms_cm':float((states[later,i,3]-states[j,i,3])*100) if valid_later else None,
            'max_foot_displacement_300ms_cm':float((states[later,i,32:34].max()-states[j,i,32:34].max())*100) if valid_later else None,
            'foot_margin_300ms_cm':float((.86-states[later,i,32:34].max())*100) if valid_later else None,
            'quality_longest_s':float(longest(allgood[:,i:i+1],dt[:,i:i+1])[0]),
            'support_only_longest_s':float(longest(groups['support'][:,i:i+1],dt[:,i:i+1])[0])}
        rows.append(row)
        frame=[]
        for age in np.arange(0,.601,.02):
            at=min(int(np.searchsorted(time,time[j]+age-1e-7)),T-1)
            frame.append([age,float(states[at,i,5]),float(.86-states[at,i,32:34].max()),float(states[at,i,3]-states[j,i,3])])
        aligned.append(frame)
    nfailed=int((~full).sum());failed=[r for r in rows if not r['recovered']]
    stats={field:quantile([r[field] for r in rows if r[field] is not None]) for field in
        ['pair_to_exit_s','pair_body_vx_mps','pair_max_foot_x_m','body_displacement_300ms_cm','max_foot_displacement_300ms_cm','foot_margin_300ms_cm','quality_longest_s','support_only_longest_s']}
    # Among the available support opportunities, identify violated predicates.
    eligible=groups['support'];window_count=eligible.sum()
    miss_fraction={k:float((eligible&~v).sum()/window_count) if window_count else None for k,v in groups.items() if k!='support'}
    result={'version':label,'n':n,'entered':int(e.entered[:,0].sum()),'paired':int(e.pair[:,0].sum()),
        'recovered':int(full.sum()),'recovery_departure':int(seq[:,0].sum()),
        'unrecovered':nfailed,'first_exit_before_recovery':sum(r['exit_before_recovery'] for r in failed),
        'unrecovered_forward_exit':sum(r['exit_forward_guard'] for r in failed),
        'unrecovered_downward_exit':sum(r['exit_downward_guard'] for r in failed),
        'support_only100ms':int(support_only.sum()),'all_gates100ms':int(full.sum()),
        'diagnostic_remove_one_predicate':removals,
        'diagnostic_remove_velocity_and_heading':int((longest(velocity_heading,dt)>=.1-1e-6).sum()),
        'diagnostic_remove_velocity_and_all_rotation':int((longest(velocity_rotation,dt)>=.1-1e-6).sum()),
        'predicate_failed_fraction_given_support':miss_fraction,'event_aligned_statistics':stats,
        'rows':rows,'interpretation_limit':'Observed metric bottlenecks / predicate rescoring. No change of policy or success definition, no causal controller ablation.'}
    return result,np.asarray(aligned)


def main():
    archive=RESEARCH/'logs/insights_height_transfer_20261016/h07/n128/TRACE.npz'
    with np.load(archive) as z:old_s=z['states'][:,:128];old_y=z['foot_y'][:,:128]
    ss=[];ys=[]
    for off in [11400000,11400064]:
        with np.load(OUT/'evaluation'/f'n64_{off}'/'TRACE.npz') as z:ss.append(z['states']);ys.append(z['foot_y'])
    current_s=np.concatenate(ss,1);current_y=np.concatenate(ys,1)
    old,old_aligned=diagnose(old_s,old_y,'연결 PPO120')
    current,current_aligned=diagnose(current_s,current_y,'source250')
    result={'historical':old,'current':current,
        'note':'Identical historical recovery criteria applied to both. Different from the single-drop support/pose1s+2s criterion.'}
    path=OUT/'RECOVERY_GAP_ANALYSIS.json';path.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    np.savez_compressed(OUT/'EVENT_ALIGNED_DIAGNOSIS.npz',historical=old_aligned,current=current_aligned,
        fields=np.array(['time_after_first_pair_s','cached_body_vx_mps','front_foot_edge_margin_m','body_forward_displacement_m']))
    for name,doc in [('historical',old),('current',current)]:
        print(name,json.dumps({k:v for k,v in doc.items() if k!='rows'},ensure_ascii=False,indent=2))
    print('SAVED',path)

if __name__=='__main__':main()
