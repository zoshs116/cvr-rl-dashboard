// App-owned offline experiment. Production observation/action/PD code is read only.
// No DDS initialization, ROS node, robot command or production socket.
#include <pybind11/pybind11.h>
#include <pybind11/numpy.h>
#include <pybind11/stl.h>
#define main unused_headless_comparison_main
#include "/home/hyeon/HandStand/deploy/robots/go2/tools/go2_mujoco_headless_compare.cpp"
#undef main
#include <chrono>
namespace py=pybind11;
class FlatCapture {
 mjModel* m=nullptr; mjData* d=nullptr; mjData* display=nullptr;
 std::shared_ptr<DirectArticulation> robot;std::unique_ptr<isaaclab::ManagerBasedRLEnv> env;
 std::vector<float> obs,action,target;int tx=-1;std::string socket_path;
 void pose_packet(){
  // Simulated oracle pose, NOT Point-LIO output. Preserve the original IMU/base convention.
  const auto q=env->cfg["external_position_hold"]["imu_to_base_quaternion_xyzw"];
  Eigen::Quaternionf qib(q[3].as<float>(),q[0].as<float>(),q[1].as<float>(),q[2].as<float>());
  Eigen::Quaternionf qb(d->qpos[3],d->qpos[4],d->qpos[5],d->qpos[6]);
  auto qi=qb*qib.normalized().conjugate();
  std::ostringstream packet;packet<<std::setprecision(10)<<"GO2PH1 "<<env->episode_length+1<<' '
   <<std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
  for(int i=0;i<3;++i)packet<<' '<<d->qpos[i];packet<<' '<<qi.x()<<' '<<qi.y()<<' '<<qi.z()<<' '<<qi.w();
  sockaddr_un dest{};dest.sun_family=AF_UNIX;std::strncpy(dest.sun_path,socket_path.c_str(),sizeof(dest.sun_path)-1);
  auto text=packet.str();::sendto(tx,text.data(),text.size(),MSG_DONTWAIT,reinterpret_cast<sockaddr*>(&dest),sizeof(dest));
 }
public:
 FlatCapture(const std::string& scene,const std::string& deploy,const std::string& controller,const std::string& policy){
  char error[2048]{};m=mj_loadXML(scene.c_str(),nullptr,error,sizeof(error));if(!m)throw std::runtime_error(error);
  d=mj_makeData(m);display=mj_makeData(m);auto cfg=YAML::LoadFile(deploy);auto fix=YAML::LoadFile(controller)["FSM"]["FixStand"];
  const int key=mj_name2id(m,mjOBJ_KEY,"handstand_start");if(key<0)throw std::runtime_error("Missing initial keyframe");
  mj_resetDataKeyframe(m,d,key);mj_forward(m,d);
  auto qs=fix["qs"].as<std::vector<std::vector<double>>>();auto ts=fix["ts"].as<std::vector<double>>();auto kp=fix["kp"].as<std::vector<double>>(),kd=fix["kd"].as<std::vector<double>>();
  qs[0].assign(d->sensordata,d->sensordata+12);
  for(int k=0;k<int(std::round(3/m->opt.timestep));++k){double t=k*m->opt.timestep;int seg=t<ts[1]?0:1;double a=std::clamp((t-ts[seg])/(ts[seg+1]-ts[seg]),0.,1.);
   for(int j=0;j<12;++j)d->ctrl[j]=kp[j]*(qs[seg][j]+a*(qs[seg+1][j]-qs[seg][j])-d->sensordata[j])-kd[j]*d->sensordata[12+j];mj_step(m,d);}
  robot=std::make_shared<DirectArticulation>(m,d);robot->data.joystick->ly.smooth=1;robot->data.joystick->lx.smooth=1;robot->data.joystick->rx.smooth=1;
  env=std::make_unique<isaaclab::ManagerBasedRLEnv>(cfg,robot);env->alg=std::make_unique<isaaclab::ClippedOrtRunner>(policy,cfg["policy_action_clip"].as<float>());env->reset();
  socket_path=cfg["external_position_hold"]["socket_path"].as<std::string>();if(socket_path.rfind("/tmp/cvr_v18_",0)!=0)throw std::runtime_error("Isolated socket required");
  tx=::socket(AF_UNIX,SOCK_DGRAM|SOCK_NONBLOCK,0);action.assign(12,0);target=env->action_manager->processed_actions();
 }
 ~FlatCapture(){if(tx>=0)::close(tx);env.reset();robot.reset();if(display)mj_deleteData(display);if(d)mj_deleteData(d);if(m)mj_deleteModel(m);}
 py::dict sample(float vx,float yaw){
  pose_packet();robot->data.joystick->ly(vx);robot->data.joystick->rx(yaw);robot->data.joystick->lx(0);
  ++env->episode_length;robot->update();obs=env->observation_manager->compute().at("obs");if(obs.size()!=235)throw std::runtime_error("235 ABI mismatch");
  action=env->alg->act({{"obs",obs}});env->action_manager->process_action(action);target=env->action_manager->processed_actions();
  py::dict out;out["obs"]=obs;out["action"]=action;
  std::vector<double> mech(64),drive(36),feet(24),imu(12),hold(7);
  for(int j=0;j<7;++j)mech[j]=d->qpos[j];for(int j=0;j<6;++j)mech[7+j]=d->qvel[j];
  const char* legs[4]{"FR","FL","RR","RL"};const char* parts[3]{"hip","thigh","calf"};
  auto force=contacts(m,d);for(int i=0;i<4;++i)mech[37+i]=force.force[i];
  mj_copyData(display,m,d);mj_forward(m,display);
  for(int j=0;j<12;++j){std::string stem=std::string(legs[j/3])+"_"+parts[j%3];int id=mj_name2id(m,mjOBJ_JOINT,(stem+"_joint").c_str()),dof=m->jnt_dofadr[id];
   mech[13+j]=d->qpos[m->jnt_qposadr[id]];mech[25+j]=d->qvel[dof];drive[j]=d->ctrl[j];drive[12+j]=d->qfrc_actuator[dof];drive[24+j]=d->sensordata[24+j];
   int art=0;while(int(robot->data.joint_ids_map[art])!=j)++art;mech[52+j]=target[art];}
  for(int leg=0;leg<4;++leg){int id=mj_name2id(m,mjOBJ_GEOM,legs[leg]);mjtNum v[6]{};mj_objectVelocity(m,display,mjOBJ_GEOM,id,v,0);
   for(int k=0;k<3;++k){feet[leg*6+k]=display->geom_xpos[id*3+k];feet[leg*6+3+k]=v[k+3];}}
  for(int k=0;k<3;++k){imu[k]=robot->data.projected_gravity_b[k];imu[3+k]=robot->data.root_ang_vel_b[k];imu[6+k]=d->sensordata[m->sensor_adr[mj_name2id(m,mjOBJ_SENSOR,"imu_acc")]+k];imu[9+k]=robot->data.root_lin_vel_w[k];}
  auto h=env->external_position_hold_output;hold={double(h.source_valid),double(h.anchor_ready),double(h.correction_engaged),h.source_age_s,h.forward_error_m,h.proposed_command_x,h.applied_command_x};
  out["mechanical"]=mech;out["drive"]=drive;out["feet"]=feet;out["imu"]=imu;out["hold"]=hold;out["time"]=d->time;return out;
 }
 void advance(){
  auto& a=robot->data;for(int k=0;k<int(std::round(env->step_dt/m->opt.timestep));++k){
   for(int j=0;j<12;++j){int sdk=int(a.joint_ids_map[j]);d->ctrl[sdk]=a.joint_stiffness[sdk]*(target[j]-d->sensordata[sdk])-a.joint_damping[sdk]*d->sensordata[12+sdk];}mj_step(m,d);}
 }
 py::array_t<double> rays(){
  // Display-only environment raycast. This array is NEVER passed to the actor.
  mj_copyData(display,m,d);mj_forward(m,display);std::vector<double> points;const Eigen::Quaterniond q(d->qpos[3],d->qpos[4],d->qpos[5],d->qpos[6]);
  Eigen::Vector3d origin=Eigen::Vector3d(d->qpos[0],d->qpos[1],d->qpos[2])+q*Eigen::Vector3d(.28216,0,-.02467);
  mjtByte mask[6]{1,1,0,0,0,0}; // only environment, no robot visual/collision geometry
  for(int ring=0;ring<16;++ring)for(int i=0;i<120;++i){double el=(-70.+ring*8.)*M_PI/180,az=2*M_PI*i/120;
   auto dir=q*Eigen::Vector3d(cos(el)*cos(az),cos(el)*sin(az),sin(el));int geom=-1;double range=mj_ray(m,display,origin.data(),dir.data(),mask,1,-1,&geom);
   if(range>=.05&&range<=8)for(int k=0;k<3;++k)points.push_back(origin[k]+range*dir[k]);}
  py::array_t<double> out({int(points.size()/3),3});std::copy(points.begin(),points.end(),out.mutable_data());return out;
 }
};
PYBIND11_MODULE(v18_flat_capture,m){py::class_<FlatCapture>(m,"Capture").def(py::init<const std::string&,const std::string&,const std::string&,const std::string&>()).def("sample",&FlatCapture::sample).def("advance",&FlatCapture::advance).def("rays",&FlatCapture::rays);}
