#!/usr/bin/env python3
"""Save /map as <name>.pgm + <name>.yaml (nav2 map_server format).
usage (in scripts/ros_env.sh shell, mapping running):  python mac/scripts/save_map.py ~/maps/room
ponytail: replaces `map_saver_cli`, which timed out ("Failed to spin map subscription") over the
phone hotspot; a plain transient-local subscription gets the map fine."""
import os, sys
import rclpy
from nav_msgs.msg import OccupancyGrid
from rclpy.qos import QoSProfile, DurabilityPolicy, ReliabilityPolicy


def pgm_value(v):
    """Occupancy (-1 unknown, 0..100) -> trinary PGM grey, same thresholds as map_saver."""
    return 205 if v < 0 else (0 if v >= 65 else (254 if v <= 25 else 205))


def save(m, path):
    w, h = m.info.width, m.info.height
    rows = (bytes(pgm_value(m.data[y * w + x]) for x in range(w)) for y in range(h - 1, -1, -1))
    with open(path + '.pgm', 'wb') as f:
        f.write(b'P5\n%d %d\n255\n' % (w, h) + b''.join(rows))
    o = m.info.origin.position
    with open(path + '.yaml', 'w') as f:
        f.write(f'image: {os.path.basename(path)}.pgm\nmode: trinary\nresolution: {m.info.resolution}\n'
                f'origin: [{o.x}, {o.y}, 0.0]\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.25\n')


def main():
    path = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else '~/maps/room')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rclpy.init()
    node = rclpy.create_node('save_map')
    got = []
    qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL, reliability=ReliabilityPolicy.RELIABLE)
    node.create_subscription(OccupancyGrid, '/map', got.append, qos)
    for _ in range(30):
        if got:
            break
        rclpy.spin_once(node, timeout_sec=1.0)
    if not got:
        sys.exit('no /map within 30 s: is mapping running?')
    save(got[0], path)
    m = got[0].info
    print(f'saved {path}.pgm/.yaml: {m.width}x{m.height} cells, {m.width * m.resolution:.1f} x {m.height * m.resolution:.1f} m')


if __name__ == '__main__':
    main()
