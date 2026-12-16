"""Physical two-level support history, separate from old stop/relaunch metrics."""
import json
from pathlib import Path
import sys
import numpy as np

APP=Path(__file__).resolve().parents[1];sys.path.insert(0,str(APP/'tools'))
OUT=APP/'data/studies/two-9cm-wide-20261113';H=.09;DEPTH=.8;WIDTH=3.

def first_stamp(mask,times,dt,duration):
    age=0.
    for j,value in enumerate(mask):
        age=age+dt[j] if value else 0.
        if age>=duration-1e-8:return j,float(times[j])
    return None,None

def score(h):
    """One case, actual solved2ms intervals and actual signed vertical loads."""
    h=np.asarray(h,float);times=h[:,1];dt=h[:,1]-h[:,0];bw=h[:,13]
    feet=h[:,[16,24]];z=h[:,[18,26]];y=h[:,[17,25]];load=h[:,84:86]
    upright=h[:,12]>.65
    first_on=(feet>.505)&(feet<1.295)&(abs(y)<WIDTH/2)&(abs(z-(.022-H))<.025)&(load>=.1*bw[:,None])&upright[:,None]
    second_on=(feet>1.305)&(abs(z-(.022-2*H))<.025)&(load>=.1*bw[:,None])&upright[:,None]
    first=[];second=[]
    for foot in [0,1]:
        _,one=first_stamp(first_on[:,foot],times,dt,.04);first.append(one)
        eligible=second_on[:,foot]&(times>=(np.inf if one is None else one))
        _,two=first_stamp(eligible,times,dt,.04);second.append(two)
    entry_hits=np.flatnonzero(first_on.any(1));entry=None if not len(entry_hits)else float(times[entry_hits[0]])
    # Front support continuity permits brief control/contact transitions.
    bad=(h[:,12]<.3)|(h[:,94:96].sum(1)>.2*bw)|(load.sum(1)<.25*bw)
    bad&=times>=(np.inf if entry is None else entry)
    _,lost=first_stamp(bad,times,dt,.04)
    level=np.where(h[:,2]<.5,0,np.minimum(np.floor((h[:,2]-.5)/DEPTH)+1,2))
    floor=np.where(abs(h[:,3])<=WIDTH/2,-H*level,-2*H);clear=h[:,4]-floor
    fall_times=[]
    for condition,duration in [((clear<.12)&(h[:,12]<.25),.2),((h[:,91]>=.2*bw)&((clear<.12)|(h[:,12]<.25)),.12),(h[:,91]>=.5*bw,.25)]:
        _,stamp=first_stamp(condition,times,dt,duration)
        if stamp is not None:fall_times.append(stamp)
    fallen=None if not fall_times else min(fall_times)
    limit=min(v for v in [lost,fallen,np.inf]if v is not None)
    ordered=None if any(v is None for v in second)else max(second)
    continuous=ordered is not None and ordered<limit-1e-7
    stable=second_on.any(1)&(load.sum(1)>=.5*bw)&upright
    length=500;cs=np.r_[0,np.cumsum(stable.astype(int))]
    ends=np.arange(length-1,len(h));begins=ends-length+1
    window=(cs[ends+1]-cs[begins])>=.9*length
    window&=stable[ends]&(times[begins]>=(np.inf if ordered is None else ordered))&(times[ends]<limit-1e-7)
    hits=ends[window];balanced=None if not len(hits)else float(times[hits[0]])
    retained=False;retention_time=None
    if balanced is not None:
        future=balanced+2;index=int(np.searchsorted(times,future-1e-7))
        retained=bool(index<len(h) and future<limit-1e-7 and stable[index])
        if retained:retention_time=float(times[index])
    full_horizon=bool(retained and limit==np.inf and stable[-1])
    if ordered is None:reason='second_level_not_completed' if all(v is not None for v in first)else 'first_level_not_completed'
    elif not continuous:reason='support_or_pose_lost_before_two_levels'
    elif balanced is None:reason='no_final_one_second_balance'
    elif not retained:reason='final_balance_not_retained_two_seconds'
    elif not full_horizon:reason='completed_then_later_lost_support_or_pose'
    else:reason='two_levels_and_final_support_verified'
    return dict(first_foot_support_times_s=first,second_ordered_foot_support_times_s=second,
        first_level_both=all(v is not None for v in first),second_level_both_ordered=ordered is not None,
        first_entry_s=entry,two_levels_continuous=continuous,two_levels_time_s=ordered,
        final_one_second_time_s=balanced,final_plus_two_seconds=retained,retention_confirmed_time_s=retention_time,
        retained_to_horizon=full_horizon,support_or_pose_loss_time_s=lost,physical_fall_time_s=fallen,
        reason=reason,final_base_x_m=float(h[-1,2]),final_front_foot_x_m=feet[-1].tolist())

def main():
    aggregate={}
    for folder in sorted((OUT/'evaluation').glob('*')):
        if not (folder/'COMPLETED.json').exists():continue
        version=folder.name.rsplit('_',1)[0];offset=int(folder.name.rsplit('_',1)[1])
        if (folder/'SCORES.json').exists():doc=json.loads((folder/'SCORES.json').read_text())
        else:
            with np.load(folder/'TRACE.npz') as z:
                high=z['high']
                if version=='source250':
                    forces=z['forces'];high[:,:,84:86]=forces[:,:,[1,0]];high[:,:,94:96]=forces[:,:,6:8];high[:,:,91]=forces[:,:,8]
                rows=[dict(case=i,case_id=offset+i,**score(high[i]))for i in range(len(high))]
            doc=dict(version=version,offset=offset,n=len(rows),rows=rows)
            (folder/'SCORES.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2,allow_nan=False))
        aggregate.setdefault(version,[]).extend([dict(source_folder=str(folder),**r)for r in doc['rows']])
    final={}
    for version,rows in aggregate.items():
        fields=['first_level_both','second_level_both_ordered','two_levels_continuous','final_plus_two_seconds','retained_to_horizon']
        counts={k:sum(bool(r[k])for r in rows)for k in fields}
        counts['final_one_second']=sum(r['final_one_second_time_s']is not None for r in rows)
        counts['physical_fall']=sum(r['physical_fall_time_s']is not None for r in rows)
        reasons={k:sum(r['reason']==k for r in rows)for k in set(r['reason']for r in rows)}
        final[version]=dict(n=len(rows),counts=counts,reasons=reasons,rows=rows)
        print(version,len(rows),counts,reasons,flush=True)
    (OUT/'SUMMARY.json').write_text(json.dumps(dict(protocol=json.loads((OUT/'PLAN.json').read_text()),versions=final),ensure_ascii=False,indent=2,allow_nan=False))

if __name__=='__main__':main()
