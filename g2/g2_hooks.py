"""Read-only HumanSim resolver tap and Jackal model witness attachment."""
import json
import os
from pathlib import Path
import xml.etree.ElementTree as ET


def people(manager):
    pool = manager._pool
    rows = manager._own_rows()
    result = {}
    for i in rows:
        key = str(int(pool.agent_ids[i]))
        if key in result:
            raise ValueError("Duplicate HumanSim ID")
        result[key] = [float(x) for x in (*pool.pos[i, :2], *pool.vel[i, :2],
                                         pool.agent_radius[i], *pool.goal_pos[i, :2])]
    return result


def record(manager, before, after):
    header = manager._header()
    path = Path(os.environ["CARDX_G2_TRANSACTION"])
    parts = path.read_text(encoding="ascii").split()
    token, episode = parts if len(parts) == 2 else ("", "")
    event = dict(command_token=token, episode=episode, stamp=header.stamp.sec * 10**9 + header.stamp.nanosec,
                 frame=header.frame_id, tick=manager._tick_count, dt=round(manager._dt * 10**9),
                 before=before, after=after)
    with Path(os.environ["CARDX_G2_PEOPLE_LOG"]).open("a", encoding="utf8") as stream:
        stream.write(json.dumps(event, allow_nan=False, separators=(",", ":")) + "\n")


def instrument(xml):
    root = ET.fromstring(xml)
    if (root.tag != "robot" or root.find("./link[@name='base_link']") is None
            or root.find(".//plugin[@name='g2::Witness']") is not None
            or xml.count("</robot>") != 1):
        raise ValueError("Unexpected Jackal description")
    # Avoid reserializing namespaces, sensor configuration or physics.
    witness = '<gazebo><plugin name="g2::Witness" filename="libcardx_witness.so"/></gazebo>'
    return xml.replace("</robot>", witness + "</robot>")


def observe_drive(merged):
    params = merged["jackal_velocity_controller"]["ros__parameters"]
    params["publish_limited_velocity"] = True
    # Bind the rendered dimensions, including the Gazebo separation multiplier.
    with Path(os.environ["CARDX_G2_DRIVE_LOG"]).open("a", encoding="utf8") as stream:
        stream.write(json.dumps(params, allow_nan=False, separators=(",", ":")) + "\n")
