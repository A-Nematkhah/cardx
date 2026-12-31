#include "Body.hh"
#include <gz/sim/EventManager.hh>
#include <gz/sim/components/Collision.hh>
#include <gz/sim/components/Model.hh>
#include <gz/sim/components/World.hh>
int main() {
  for (auto r : {.25,.3,.45}) {
    auto model = g2::cylinder(r);
    const auto *link = model.LinkByIndex(0);
    if (link->EnableGravity() || model.Static()) return 1;
    auto shape = link->CollisionByIndex(0)->Geom()->CylinderShape();
    if (shape->Radius()!=r || shape->Length()!=1.66) return 2;
  }
  if (g2::visual("mannequin").find("mannequin-exp")==std::string::npos) return 3;
  using namespace gz::sim;
  EntityComponentManager ecm;
  EventManager events;
  auto world = ecm.CreateEntity();
  ecm.CreateComponent(world,components::World());
  g2::Bodies bodies;
  bodies.place("p0", .3, 1., 2., 0.);
  bodies.flush(ecm,events,world);
  auto id = ecm.EntityByComponents(components::Model());
  if (!id || !ecm.EntityByComponents(components::Collision())) return 5;
  bodies.place("p0", .3, 2., 2., 0.);
  bodies.flush(ecm,events,world);
  auto cmd = ecm.Component<components::WorldPoseCmd>(id);
  if (!cmd || cmd->Data().Pos().X()!=2.) return 6;
  bodies.prune(std::map<std::string,int>{},ecm);
  if (!ecm.HasEntitiesMarkedForRemoval()) return 7;
  try { g2::cylinder(0.); } catch (const std::runtime_error &) {return 0;}
  return 4;
}
