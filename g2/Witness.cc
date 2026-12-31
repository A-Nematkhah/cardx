// Passive Jackal model system. Never writes a command or advances the world.
#include <gz/plugin/Register.hh>
#include <gz/sim/System.hh>
#include <gz/sim/Util.hh>
#include <gz/sim/components/Collision.hh>
#include <gz/sim/components/ContactSensorData.hh>
#include <gz/sim/components/Joint.hh>
#include <gz/sim/components/JointVelocityCmd.hh>
#include <gz/sim/components/Link.hh>
#include <gz/sim/components/LinearVelocity.hh>
#include <gz/sim/components/AngularVelocity.hh>
#include <gz/sim/components/Name.hh>
#include <nlohmann/json.hpp>
#include <cstdlib>
#include <fstream>
#include <set>
#include <stdexcept>

namespace g2 {
using namespace gz::sim;
namespace c = gz::sim::components;
using Json = nlohmann::json;

Json Contacts(const gz::msgs::Contacts &data, Entity self) {
  auto pairs = Json::array();
  for (const auto &hit : data.contact()) {
    auto a = hit.collision1().id(), b = hit.collision2().id();
    if (!a || !b || (a != self && b != self) || a == b)
      throw std::runtime_error("Invalid contact entity");
    pairs.push_back({a, b});
  }
  return pairs;
}

class Witness final : public System, public ISystemConfigure,
                      public ISystemPreUpdate, public ISystemPostUpdate {
  Entity model{kNullEntity}, base{kNullEntity};
  std::set<Entity> shapes;
  std::map<std::string, Entity> joints;
  std::ofstream stream;
  std::string token;
  static std::string transaction() {
    auto path = std::getenv("CARDX_G2_TRANSACTION");
    std::string id;
    if (path) std::ifstream(path) >> id;
    if (id.size() != 64 || id.find_first_not_of("0123456789abcdef") != std::string::npos)
      return "";
    return id;
  }
  bool belongs(Entity id, const EntityComponentManager &ecm) const {
    while (id != kNullEntity && id != model) id = ecm.ParentEntity(id);
    return id == model;
  }

 public:
  void Configure(const Entity &id, const std::shared_ptr<const sdf::Element> &,
                 EntityComponentManager &, EventManager &) override {
    model = id;
    const char *path = std::getenv("CARDX_G2_NATIVE_LOG");
    if (!path || !*path) throw std::runtime_error("Missing G2 log path");
    stream.exceptions(std::ios::failbit | std::ios::badbit);
    stream.open(path, std::ios::app);
  }

  void PreUpdate(const UpdateInfo &, EntityComponentManager &ecm) override {
    token = transaction();
    if (!shapes.empty()) return;
    ecm.Each<c::Collision>([&](Entity id, const c::Collision *) {
      if (belongs(id, ecm)) shapes.insert(id);
      return true;
    });
    for (auto id : shapes)
      if (!ecm.Component<c::ContactSensorData>(id))
        ecm.CreateComponent(id, c::ContactSensorData());
    ecm.Each<c::Joint, c::Name>([&](Entity id, const c::Joint *, const c::Name *name) {
      if (belongs(id, ecm) && name->Data().find("_wheel_joint") != std::string::npos)
        joints.emplace(name->Data(), id);
      return true;
    });
    ecm.Each<c::Link, c::Name>([&](Entity id, const c::Link *, const c::Name *name) {
      if (belongs(id, ecm) && name->Data() == "base_link") base = id;
      return true;
    });
    if (base && !ecm.Component<c::WorldLinearVelocity>(base))
      ecm.CreateComponent(base, c::WorldLinearVelocity());
    if (base && !ecm.Component<c::WorldAngularVelocity>(base))
      ecm.CreateComponent(base, c::WorldAngularVelocity());
  }

  void PostUpdate(const UpdateInfo &info, const EntityComponentManager &ecm) override {
    if (info.paused) return;
    using namespace std::chrono;
    Json out{{"stamp", duration_cast<nanoseconds>(info.simTime).count()},
             {"dt", duration_cast<nanoseconds>(info.dt).count()},
             {"iteration", info.iterations}, {"model", model}, {"shapes", shapes}};
    auto pairs = Json::array();
    bool complete = !shapes.empty() && joints.size() == 4 && base;
    for (auto id : shapes) {
      auto sensor = ecm.Component<c::ContactSensorData>(id);
      if (!sensor || !belongs(id, ecm)) { complete = false; continue; }
      for (const auto &pair : Contacts(sensor->Data(), id)) {
        pairs.push_back(pair);
        for (auto &item : pair) {
          Entity other = item.get<Entity>();
          out["names"][std::to_string(other)] = scopedName(other, ecm, "::", false);
        }
      }
    }
    out["pairs"] = pairs;
    for (const auto &[name, id] : joints) {
      auto cmd = ecm.Component<c::JointVelocityCmd>(id);
      if (!cmd || cmd->Data().size() != 1) { complete = false; continue; }
      out["wheels"][name] = cmd->Data()[0];
    }
    out["model_name"] = scopedName(model, ecm, "::", false);
    auto v = ecm.Component<c::WorldLinearVelocity>(base);
    auto w = ecm.Component<c::WorldAngularVelocity>(base);
    if (base && v && w) {
      auto p = worldPose(base, ecm);
      out["robot"] = {p.Pos().X(), p.Pos().Y(), v->Data().X(), v->Data().Y(),
                      p.Rot().Yaw(), w->Data().Z()};
    } else complete = false;
    out["command_token"] = token;
    out["complete"] = complete && !token.empty() && token == transaction();
    stream << out.dump() << std::endl;
  }
};
}

#ifndef G2_UNIT
GZ_ADD_PLUGIN(g2::Witness, gz::sim::System, gz::sim::ISystemConfigure,
              gz::sim::ISystemPreUpdate, gz::sim::ISystemPostUpdate)
#else
int main() {
  gz::msgs::Contacts data;
  if (!g2::Contacts(data, 7).empty()) return 1;
  for (auto id : {12, 13}) {
    auto hit = data.add_contact();
    hit->mutable_collision1()->set_id(7);
    hit->mutable_collision2()->set_id(id);
  }
  if (g2::Contacts(data, 7).size() != 2) return 2;
  try { g2::Contacts(data, 8); } catch (const std::runtime_error &) { return 0; }
  return 3;
}
#endif
