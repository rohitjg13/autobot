#!/usr/bin/env python3
"""Named places on a map: save a pose under a name, then drive there with Nav2.
usage (in a scripts/ros_env.sh shell, navigation.launch.py running):
  python mac/scripts/places.py save door          # robot's current pose (/amcl_pose)
  python mac/scripts/places.py save door --click  # next rviz "Publish Point" click (yaw 0)
  python mac/scripts/places.py go door            # NavigateToPose, waits, prints result
  python mac/scripts/places.py list | rm door
  --map ~/maps/room.yaml  (default) -> places live in ~/maps/room_places.yaml
`go_to(name)` is the LLM's go_to tool later."""
import argparse, math, os, sys
import yaml


def places_file(map_yaml):
    return os.path.splitext(os.path.expanduser(map_yaml))[0] + '_places.yaml'


def load(path):
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return yaml.safe_load(f) or {}


def store(path, places):
    with open(path, 'w') as f:
        yaml.safe_dump(places, f, sort_keys=True)


def yaw_of(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def wait_for(node, topic_type, topic, qos, timeout):
    import rclpy
    got = []
    sub = node.create_subscription(topic_type, topic, got.append, qos)
    for _ in range(int(timeout * 10)):
        if got:
            break
        rclpy.spin_once(node, timeout_sec=0.1)
    node.destroy_subscription(sub)
    return got[0] if got else None


def current_pose(node, click):
    from rclpy.qos import QoSProfile, DurabilityPolicy
    if click:
        from geometry_msgs.msg import PointStamped
        print('click a spot with rviz "Publish Point"...')
        m = wait_for(node, PointStamped, '/clicked_point', 10, 120)
        return m and (m.point.x, m.point.y, 0.0)
    from geometry_msgs.msg import PoseWithCovarianceStamped
    # AMCL publishes /amcl_pose transient-local, so the last pose arrives even if the robot is still
    m = wait_for(node, PoseWithCovarianceStamped, '/amcl_pose',
                 QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL), 10)
    return m and (m.pose.pose.position.x, m.pose.pose.position.y, yaw_of(m.pose.pose.orientation))


def go_to(node, place, timeout=180.0):
    """Drive to place {x, y, yaw} in frame map. Returns (ok, message)."""
    import rclpy
    from rclpy.action import ActionClient
    from nav2_msgs.action import NavigateToPose
    from action_msgs.msg import GoalStatus
    client = ActionClient(node, NavigateToPose, '/navigate_to_pose')
    if not client.wait_for_server(timeout_sec=10):
        return False, 'Nav2 not running (/navigate_to_pose has no server)'
    goal = NavigateToPose.Goal()
    goal.pose.header.frame_id = 'map'
    goal.pose.header.stamp = node.get_clock().now().to_msg()
    goal.pose.pose.position.x, goal.pose.pose.position.y = float(place['x']), float(place['y'])
    goal.pose.pose.orientation.z = math.sin(place['yaw'] / 2)
    goal.pose.pose.orientation.w = math.cos(place['yaw'] / 2)
    f = client.send_goal_async(goal)
    rclpy.spin_until_future_complete(node, f, timeout_sec=10)
    handle = f.result()
    if not handle or not handle.accepted:
        return False, 'Nav2 rejected the goal'
    r = handle.get_result_async()
    rclpy.spin_until_future_complete(node, r, timeout_sec=timeout)
    if not r.done():
        handle.cancel_goal_async()
        return False, f'timed out after {timeout:.0f} s, goal cancelled'
    status = r.result().status
    if status == GoalStatus.STATUS_SUCCEEDED:
        return True, 'arrived'
    return False, {GoalStatus.STATUS_ABORTED: 'Nav2 aborted (no path, or stuck)',
                   GoalStatus.STATUS_CANCELED: 'cancelled'}.get(status, f'failed (status {status})')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('cmd', choices=['save', 'go', 'list', 'rm'])
    p.add_argument('name', nargs='?')
    p.add_argument('--click', action='store_true', help='save: use the next rviz Publish Point click')
    p.add_argument('--map', default='~/maps/room.yaml')
    a = p.parse_args()
    path = places_file(a.map)
    places = load(path)
    if a.cmd == 'list':
        for n, pl in places.items():
            print(f"{n:15s} x={pl['x']:.2f} y={pl['y']:.2f} yaw={math.degrees(pl['yaw']):.0f} deg")
        return
    if not a.name:
        sys.exit(f'{a.cmd} needs a name')
    if a.cmd == 'rm':
        places.pop(a.name, None)
        store(path, places)
        return
    if a.cmd == 'go' and a.name not in places:
        sys.exit(f"no place '{a.name}' in {path}; have: {', '.join(places) or 'none'}")

    import rclpy
    rclpy.init()
    node = rclpy.create_node('places')
    if a.cmd == 'save':
        pose = current_pose(node, a.click)
        if not pose:
            sys.exit('no pose: is navigation.launch.py running (and the robot localized)?')
        places[a.name] = {'x': round(pose[0], 3), 'y': round(pose[1], 3), 'yaw': round(pose[2], 3)}
        store(path, places)
        print(f'saved {a.name}: {places[a.name]} -> {path}')
    else:
        print(f'going to {a.name} {places[a.name]}...')
        ok, msg = go_to(node, places[a.name])
        print(msg)
        sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
