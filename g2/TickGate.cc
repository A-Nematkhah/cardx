// Native G2 world gate. A disconnected owner cannot leave a free-running world.
#include <gz/plugin/Register.hh>
#include <gz/sim/System.hh>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <string>

namespace g2 {
class TickGate final : public gz::sim::System, public gz::sim::ISystemConfigure,
                       public gz::sim::ISystemPreUpdate {
  int fd = -1;
  [[noreturn]] static void stop() {
    const char msg[] = "G2 native tick denied\n";
    if (::write(STDERR_FILENO, msg, sizeof(msg)-1) < 0) std::_Exit(78);
    std::_Exit(78);
  }
  void authorize(const std::string &request) {
    char response[128];
    if (send(fd, request.data(), request.size(), MSG_NOSIGNAL) !=
        static_cast<ssize_t>(request.size())) stop();
    auto n = recv(fd, response, sizeof(response), MSG_TRUNC);
    if (n <= 0 || n >= static_cast<ssize_t>(sizeof(response)) ||
        std::string(response,n) != "OK " + request) stop();
  }
 public:
  ~TickGate() override { if (fd >= 0) close(fd); }
  void Configure(const gz::sim::Entity &, const std::shared_ptr<const sdf::Element> &,
                 gz::sim::EntityComponentManager &, gz::sim::EventManager &) override {
    const char *name = std::getenv("CARDX_G2_SOCKET");
    sockaddr_un address{};
    address.sun_family = AF_UNIX;
    if (!name || name[0]!='/' || strlen(name)>=sizeof(address.sun_path)) stop();
    strcpy(address.sun_path,name);
    fd = socket(AF_UNIX, SOCK_SEQPACKET|SOCK_CLOEXEC, 0);
    timeval timeout{3,0};
    if (fd < 0 || setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof(timeout)) ||
        setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof(timeout)) ||
        connect(fd,reinterpret_cast<sockaddr*>(&address),sizeof(address))) stop();
    authorize("READY");
  }
  void PreUpdate(const gz::sim::UpdateInfo &info, gz::sim::EntityComponentManager &) override {
    if (info.paused) return;
    using namespace std::chrono;
    if (info.dt != milliseconds(10)) stop();
    authorize("TICK " + std::to_string(info.iterations) + " " +
              std::to_string(duration_cast<nanoseconds>(info.simTime).count()));
  }
};
}
#ifdef G2_GATE_TEST
#include <gz/sim/EntityComponentManager.hh>
#include <gz/sim/EventManager.hh>
int main() {
  gz::sim::EntityComponentManager ecm;
  gz::sim::EventManager events;
  g2::TickGate gate;
  gate.Configure(1, {}, ecm, events);
  gz::sim::UpdateInfo info{};
  info.dt = std::chrono::milliseconds(10);
  info.paused = true;
  gate.PreUpdate(info,ecm);
  info.paused = false;
  for (unsigned n=1; n<=10; ++n) {
    info.iterations = n;
    info.simTime = n*info.dt;
    gate.PreUpdate(info,ecm);
  }
}
#else
GZ_ADD_PLUGIN(g2::TickGate, gz::sim::System, gz::sim::ISystemConfigure, gz::sim::ISystemPreUpdate)
#endif
