"""Build an app-owned copy with read-only telemetry; retain original dynamics."""
from pathlib import Path
import argparse
import hashlib,json,subprocess

ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path('/home/hyeon/HandStand/logs/A_handoff_chain_20261015/private')
args=argparse.ArgumentParser();args.add_argument('--with-grid',action='store_true');args.add_argument('--output',type=Path,default=ROOT/'data/final120-native');args.add_argument('--source',type=Path,default=SOURCE);args.add_argument('--canonical-intervals',action='store_true');args=args.parse_args()
SOURCE=args.source.resolve()
OUT=args.output.resolve()
assert OUT.is_relative_to(ROOT/'data')
OUT.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
source=SOURCE/'bridge.cpp';original=source.read_text()
method=r'''
 py::dict dashboard_telemetry(){
     // Observe existing fields only. Never refresh live mjData or process actions.
     const int n=int(worlds.size());py::array_t<double> drive({n,60}),feet({n,4,6});
     auto a=drive.mutable_unchecked<2>();auto f=feet.mutable_unchecked<3>();
     const char* legs[4]{"FR","FL","RR","RL"};const char* kinds[3]{"hip","thigh","calf"};
     auto* tmp=mj_makeData(model);
     for(int i=0;i<n;++i){auto* d=worlds[i]->d;
         for(int j=0;j<12;++j){std::string stem=std::string(legs[j/3])+"_"+kinds[j%3];
             const int id=mj_name2id(model,mjOBJ_JOINT,(stem+"_joint").c_str());
             const int dof=model->jnt_dofadr[id],sid=mj_name2id(model,mjOBJ_SENSOR,(stem+"_torque").c_str());
             a(i,j)=d->ctrl[j];a(i,12+j)=d->qfrc_actuator[dof];
             a(i,24+j)=sid<0?std::numeric_limits<double>::quiet_NaN():d->sensordata[model->sensor_adr[sid]];
             a(i,36+j)=model->actuator_ctrlrange[2*j];a(i,48+j)=model->actuator_ctrlrange[2*j+1];
         }
         mj_copyData(tmp,model,d);mj_forward(model,tmp);
         for(int leg=0;leg<4;++leg){const int id=mj_name2id(model,mjOBJ_GEOM,legs[leg]);mjtNum v[6]{};
             mj_objectVelocity(model,tmp,mjOBJ_GEOM,id,v,0);
             for(int k=0;k<3;++k){f(i,leg,k)=tmp->geom_xpos[id*3+k];f(i,leg,k+3)=v[k+3];}
         }
     }
     mj_deleteData(tmp);py::dict result;result["drive"]=drive;result["feet"]=feet;return result;
 }
'''
assert 'py::array_t<double> mechanical(){' in original and 'dashboard_telemetry' not in original
if args.with_grid:
    method=method.replace('py::array_t<double> drive({n,60}),feet({n,4,6});','py::array_t<double> drive({n,60}),feet({n,4,6}),input_pose({n,7}),grid({n,273,4}),grid_reference({n});')
    method=method.replace('auto a=drive.mutable_unchecked<2>();auto f=feet.mutable_unchecked<3>();','auto a=drive.mutable_unchecked<2>();auto f=feet.mutable_unchecked<3>();auto pose=input_pose.mutable_unchecked<2>();auto g=grid.mutable_unchecked<3>();auto refs=grid_reference.mutable_unchecked<1>();')
    insertion=r'''
         // Same cached articulation pose and float grid computation as the
         // original observation function; no live simulator state refresh.
         const auto& state=worlds[i]->robot->data;
         for(int k=0;k<3;++k)pose(i,k)=state.root_pos_w[k];
         pose(i,3)=state.root_quat_w.w();pose(i,4)=state.root_quat_w.x();pose(i,5)=state.root_quat_w.y();pose(i,6)=state.root_quat_w.z();
         const auto axes=isaaclab::mujoco_stair::horizontal_axes(state);
         const auto params=cfg["observations"]["mujoco_fixed_stair_height_grid"]["params"];
         const float edge=params["edge_distance"].as<float>(.5f),tread=params["tread_depth"].as<float>(.36f),drop=params["drop_height"].as<float>(.07f);
         const int count=params["num_steps"].as<int>(3);float top=-1.e9f;
         for(int xi=0;xi<21;++xi)for(int yi=0;yi<13;++yi){
             const float x=-.25f+.05f*float(xi),y=-.30f+.05f*float(yi);const int k=xi*13+yi;
             const Eigen::Vector2f point=state.root_pos_w.head<2>()+x*axes.first+y*axes.second;
             const float z=isaaclab::mujoco_stair::stair_height(point.x(),edge,tread,drop,count);
             g(i,k,0)=point.x();g(i,k,1)=point.y();g(i,k,2)=z;g(i,k,3)=worlds[i]->ready[235+k];top=std::max(top,z);
         }
         refs(i)=top;
         for(int k=0;k<273;++k){const float expected=5.f*std::clamp(float(g(i,k,2))-top,-.20f,0.f);
             if(std::abs(expected-float(g(i,k,3)))>2.e-6f)throw std::runtime_error("Recorded grid does not match actual policy observation");
         }
'''
    method=method.replace('         mj_copyData(tmp,model,d);mj_forward(model,tmp);',insertion+'\n         mj_copyData(tmp,model,d);mj_forward(model,tmp);')
    method=method.replace('result["feet"]=feet;return result;','result["feet"]=feet;result["input_pose"]=input_pose;result["grid_world"]=grid;result["grid_reference"]=grid_reference;return result;')
modified=original.replace(' py::array_t<double> mechanical(){',method+'\n py::array_t<double> mechanical(){',1)
modified=modified.replace('.def("mechanical",&NativeRecoveryBridge::mechanical)',
                          '.def("dashboard_telemetry",&NativeRecoveryBridge::dashboard_telemetry)\n  .def("mechanical",&NativeRecoveryBridge::mechanical)',1)
if args.canonical_intervals:
    header=Path('/home/hyeon/HandStand/scripts/analysis/go2_true_drop_contact_substeps.h')
    interval=header.read_text()
    marker='    rows.push_back(r);'
    assert interval.count(marker)==1
    interval=interval.replace(marker,r'''
    // App-owned canonical telemetry: identical read-only solved interval,
    // common quaternion/core-floor layout used by the mjlab recorder.
    for(int k=0;k<4;++k)r[80+k]=q[k];
    r[91]=0.;
    for(int ci=0;ci<d->ncon;++ci){
        const auto& c=d->contact[ci];
        if(std::abs(c.frame[2])<=.8)continue;
        const bool base1=m->geom_bodyid[c.geom1]==b,base2=m->geom_bodyid[c.geom2]==b;
        const bool floor1=m->geom_bodyid[c.geom1]==0,floor2=m->geom_bodyid[c.geom2]==0;
        if((base1&&floor2)||(base2&&floor1)){
            mjtNum force[6]{};mj_contactForce(m,d,ci,force);r[91]+=std::abs(force[0]);
        }
    }
'''+marker)
    copy=OUT/'canonical_contact_substeps.h';copy.write_text(interval)
    assert str(header) in modified
    modified=modified.replace(str(header),str(copy))
target=OUT/'bridge.cpp';target.write_text(modified)
build=json.loads((SOURCE/'BUILD.json').read_text());cmd=build['command']
cmd=[str(target) if a==str(source) else str(OUT/'bridge.so') if a==str(SOURCE/'bridge.so') else a for a in cmd]
dependencies=[source,SOURCE/'native.cpp',SOURCE/'handstand_stair_mujoco_adapters.h',SOURCE/'bridge.so']
import re
dependencies += [Path(p) for p in re.findall(r'#include "(/[^"]+)"', original)]
refs={str(p):sha(p) for p in dependencies if p.is_file()}
subprocess.run(cmd,check=True)
assert all(sha(Path(p))==v for p,v in refs.items())
(OUT/'BUILD.json').write_text(json.dumps({'command':cmd,'source_hashes':refs,'private_source_sha256':sha(target),'changes':'read-only telemetry getter plus Python binding; live mjData is not refreshed; original physics/controller unchanged'},indent=2))
print(OUT/'bridge.so',flush=True)
