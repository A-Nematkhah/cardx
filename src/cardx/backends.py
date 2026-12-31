"""Create a Gymnasium environment without guessing a backend from array sizes."""


def make_environment(backend, *args, crowdnav_factory=None, **kwargs):
    if backend == "crowdnav":
        from cardx.checkpoint import PilotEnvironment

        return (crowdnav_factory or PilotEnvironment)(*args, **kwargs)
    if backend == "gazebo-fixture":
        from cardx.gazebo import DrivenEnv
        from cardx.gazebo_fixture import ScriptedTransport

        if type(kwargs.get("transport")) is not ScriptedTransport:
            raise TypeError("Only isolated fixture input is allowed")
        return DrivenEnv(*args, **kwargs)
    if backend == "gazebo":
        from cardx.g2_evidence import EvidenceBridge
        from cardx.g2_channel import Session
        from cardx.gazebo import DrivenEnv
        from cardx.g2_grant import protocol

        bridge = kwargs.get("transport")
        if type(bridge) is not EvidenceBridge or type(bridge.channel) is not Session:
            raise PermissionError("Gazebo requires a reserved G2 telemetry session")
        bridge.channel.check()
        cfg = protocol()
        phase = bridge.channel.phase
        if phase in ("contract", "benchmark"):
            allowed = cfg["contract_matrix"]
        elif phase in ("one_generation", "two_generations"):
            allowed = [cfg["engineering"]]
        else:
            allowed = [cfg["target"]]
        if kwargs["profile"].contract() not in allowed:
            raise ValueError("Unapproved G2 environment")
        return DrivenEnv(*args, **kwargs)
    raise ValueError("Unknown environment backend")
