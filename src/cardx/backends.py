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
        raise PermissionError("Gazebo execution requires qualified telemetry and a dedicated pinned grant")
    raise ValueError("Unknown environment backend")
