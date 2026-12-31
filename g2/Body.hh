#pragma once
#include <gz/sim/SdfEntityCreator.hh>
#include <gz/sim/components/PoseCmd.hh>
#include <gz/sim/Model.hh>
#include <gz/sim/components/LinearVelocityCmd.hh>
#include <gz/sim/components/AngularVelocityCmd.hh>
#include <sdf/Root.hh>
#include <sdf/Model.hh>
#include <sdf/Link.hh>
#include <sdf/Collision.hh>
#include <sdf/Geometry.hh>
#include <sdf/Cylinder.hh>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <map>
#include <stdexcept>

namespace g2 {
namespace fs = std::filesystem;
inline fs::path base() {
  const auto *root = std::getenv("CARDX_G2_MANNEQUIN");
  if (!root) throw std::runtime_error("Missing experimental asset root");
  return fs::canonical(root);
}
inline std::string visual(const std::string &path) {
  fs::path file(path);
  if (file.filename() == "mannequin") file /= "mannequin.sdf";
  if (file.filename() != "mannequin.sdf")
    throw std::runtime_error("G2 permits mannequin only");
  auto dir = base() / "mannequin";
  if (file.parent_path().filename() == "rig") dir /= "rig";
  return fs::canonical(dir / "mannequin.sdf").string();
}
inline sdf::Model cylinder(double radius) {
  if (!std::isfinite(radius) || radius <= 0)
    throw std::runtime_error("Invalid pedestrian radius");
  sdf::Root root;
  if (!root.Load((base()/"body.sdf").string()).empty() || !root.Model())
    throw std::runtime_error("Invalid G2 body");
  sdf::Model model = *root.Model();
  auto *link = model.LinkByIndex(0);
  if (!link || link->EnableGravity() || link->CollisionCount()!=1)
    throw std::runtime_error("Expected one gravity-disabled human collider");
  auto *collision = link->CollisionByIndex(0);
  sdf::Geometry geom = *collision->Geom();
  if (!geom.CylinderShape()) throw std::runtime_error("Missing G2 cylinder");
  auto shape = *geom.CylinderShape();
  shape.SetRadius(radius);
  geom.SetCylinderShape(shape);
  collision->SetGeom(geom);
  return model;
}
class Bodies {
  struct Target { double radius; gz::math::Pose3d pose; };
  struct Body { gz::sim::Entity id; double radius; };
  std::map<std::string, Body> active;
  std::map<std::string, Target> pending;
 public:
  template<typename Roster>
  void prune(const Roster &people, gz::sim::EntityComponentManager &ecm) {
    for (auto it=active.begin(); it!=active.end();) {
      if (!people.count(it->first) || !ecm.HasEntity(it->second.id)) {
        if (ecm.HasEntity(it->second.id)) ecm.RequestRemoveEntity(it->second.id);
        it=active.erase(it);
      } else ++it;
    }
  }
  void place(const std::string &name, double r, double x, double y, double z) {
    if (name.empty() || !std::isfinite(x+y+z+r) || r<=0)
      throw std::runtime_error("Bad mannequin pose");
    pending[name] = Target{r, gz::math::Pose3d(x,y,z,0,0,0)};
  }
  void flush(gz::sim::EntityComponentManager &ecm, gz::sim::EventManager &events,
             gz::sim::Entity world) {
    gz::sim::SdfEntityCreator creator(ecm, events);
    for (const auto &[name,target] : pending) {
      auto it = active.find(name);
      if (it == active.end()) {
        auto model = cylinder(target.radius);
        model.SetName("cardx_human_" + name);
        model.SetRawPose(target.pose);
        auto id = creator.CreateEntities(&model);
        if (!id) throw std::runtime_error("Failed human collider creation");
        creator.SetParent(id,world);
        active.emplace(name,Body{id,target.radius});
      } else {
        if (std::abs(it->second.radius-target.radius)>1e-6)
          throw std::runtime_error("Human radius changed without despawn");
        auto id = it->second.id;
        gz::sim::Model(id).SetWorldPoseCmd(ecm,target.pose);
        ecm.SetComponentData<gz::sim::components::LinearVelocityCmd>(id,gz::math::Vector3d::Zero);
        ecm.SetComponentData<gz::sim::components::AngularVelocityCmd>(id,gz::math::Vector3d::Zero);
      }
    }
    pending.clear();
  }
};
}
