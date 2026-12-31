"""Supervised stdio endpoint. No ROS or simulator before the pinned reservation check."""
import json
import os
from pathlib import Path
import re
import select
import sys
from types import SimpleNamespace

from dispatch import Dispatch
from driver import check, digest
from owned_world import serve_owned
from overlay import ROOT


def controller_clear(packet):
    """Check post-reset controller output, independent of native wheel evidence."""
    command, = packet["commands"]
    outputs = packet["outputs"]
    stamp = packet["clock"]-10000000
    return bool(packet["lifecycle"] == "RUNNING" and packet["episode"] != packet["previous_episode"]
                and command["stamp"] == stamp and outputs and outputs[0]["stamp"] == stamp
                and all(m["token"] == packet["command_token"] and m["velocity"] == [0., 0.]
                        and stamp <= m["stamp"] <= packet["clock"] for m in [command, *outputs]))


def main():
    check(os.environ.get("CARDX_EXECUTION_SCOPE") == "reserved")
    raw = sys.stdin.buffer.readline(1048576)
    check(raw.endswith(b"\n") and len(raw) < 1048576)
    boot = json.loads(raw)
    spec, doc, uid = boot["spec"], boot["document"], boot["uid"]
    check(re.fullmatch("[0-9a-f]{32}", uid))
    auth = Dispatch(doc, spec["phase"])
    key = f"{spec['phase']}/{spec['profile']['count']}/{spec['seed']}"
    cfg = doc["manifest"]
    allowed = cfg["contract_matrix"] if spec["phase"] in ("contract", "benchmark") else [
        cfg["engineering" if spec["phase"] in ("one_generation", "two_generations") else "target"]]
    check(spec["profile"] in allowed and spec["drive"] == doc["environment"]["expected_drive"])
    check(digest(spec["scene"]) == cfg["scene_bindings"][key])
    from reset_manifest import verify_catalog
    check(verify_catalog() == doc["environment"]["reset_catalog"])
    domain = 100 + int(uid[:4], 16) % 2
    partition = "cardx_g2_"+uid
    os.environ.update(ROS_DOMAIN_ID=str(domain), GZ_PARTITION=partition,
                      GZ_DISCOVERY_MSG_PORT=str(5500+2*domain), GZ_DISCOVERY_SRV_PORT=str(5501+2*domain))
    watch = select.poll()
    watch.register(sys.stdin.buffer, select.POLLHUP | select.POLLERR)

    def guard():
        check(not watch.poll(0))
        auth.guard()

    guard()
    import rclpy
    rclpy.init(args=[])
    node = rclpy.create_node("cardx_g2_"+uid)
    try:
        check(not node.get_topic_names_and_types() or all(
            name in ("/parameter_events", "/rosout") for name, _ in node.get_topic_names_and_types()))
        authority = SimpleNamespace(document=doc, phase=spec["phase"], domain=domain, partition=partition,
                                    workspace=ROOT/uid, guard=guard, count=spec["profile"]["count"],
                                    seeds={spec["seed"]}, controller_reset_confirmed=controller_clear)
        serve_owned(authority, node, spec["scene"], spec["seed"], "gazebo-"+digest(spec["profile"]),
                    sys.stdin.buffer, sys.stdout.buffer)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
