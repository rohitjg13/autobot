"""The robot as the LLM sees it: named places, go_to, current pose, one camera frame.
Real robot = ROS 2 (Nav2 + AMCL + camera_ros), reusing mac/scripts/places.py.
FakeRobot = same interface with no ROS, for testing the agent with the robot off."""
import math, os, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'mac', 'scripts'))
import places as P  # noqa: E402  (load/store/places_file/yaw_of)

CAMERA_TOPIC = os.environ.get('AUTOBOT_CAMERA_TOPIC', '/camera/image_raw/compressed')


def nearest(places, pose, max_dist=1.5):
    """Name of the saved place closest to pose (x, y, yaw), or None if none within max_dist m."""
    if not pose or not places:
        return None
    name, pl = min(places.items(), key=lambda kv: math.dist((kv[1]['x'], kv[1]['y']), pose[:2]))
    return name if math.dist((pl['x'], pl['y']), pose[:2]) <= max_dist else None


class Robot:
    """ROS runs in a background thread (executor), so the camera and pose stay live while a
    goal is driving and the web dashboard can read them from other threads."""

    def __init__(self, map_yaml='~/maps/room.yaml'):
        import threading, rclpy
        from rclpy.action import ActionClient
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.qos import QoSProfile, DurabilityPolicy, qos_profile_sensor_data
        from geometry_msgs.msg import PoseWithCovarianceStamped
        from sensor_msgs.msg import CompressedImage
        from nav2_msgs.action import NavigateToPose
        from action_msgs.srv import CancelGoal
        rclpy.init()
        self.node = rclpy.create_node('autobot_llm')
        self.path = P.places_file(map_yaml)
        self._pose, self._frame, self._frame_t = None, None, 0.0
        # AMCL publishes transient-local: the last pose arrives even if the robot is standing still
        self.node.create_subscription(PoseWithCovarianceStamped, '/amcl_pose', self._on_pose,
                                      QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.node.create_subscription(CompressedImage, CAMERA_TOPIC, self._on_frame, qos_profile_sensor_data)
        self.nav = ActionClient(self.node, NavigateToPose, '/navigate_to_pose')
        self.cancel_cli = self.node.create_client(CancelGoal, '/navigate_to_pose/_action/cancel_goal')
        self.Goal = NavigateToPose.Goal
        ex = SingleThreadedExecutor()
        ex.add_node(self.node)
        threading.Thread(target=ex.spin, daemon=True).start()

    def _on_pose(self, m):
        p = m.pose.pose
        self._pose = (p.position.x, p.position.y, P.yaw_of(p.orientation))

    def _on_frame(self, m):
        self._frame, self._frame_t = bytes(m.data), time.time()

    @staticmethod
    def _wait(future, timeout):
        end = time.time() + timeout
        while not future.done() and time.time() < end:
            time.sleep(0.05)
        return future.result() if future.done() else None

    def places(self):
        return P.load(self.path)

    def pose(self):
        """(x, y, yaw) in map, or None if AMCL isn't running/localized."""
        return self._pose

    def frame(self):
        """Latest camera JPEG (< 2 s old), or None (camera off: robot.launch.py camera:=true)."""
        return self._frame if time.time() - self._frame_t < 2 else None

    def save_place(self, name):
        pose = self.pose()
        if not pose:
            return False, 'no pose: is navigation running and the robot localized?'
        places = self.places()
        places[name] = {'x': round(pose[0], 3), 'y': round(pose[1], 3), 'yaw': round(pose[2], 3)}
        P.store(self.path, places)
        return True, f'saved {name} at x={pose[0]:.2f} y={pose[1]:.2f}'

    def go_to(self, name, timeout=180.0):
        # ponytail: same steps as places.go_to, but waits on futures instead of spinning (the
        # executor thread spins); keep the two in step if Nav2 handling changes
        from action_msgs.msg import GoalStatus
        place = self.places().get(name)
        if not place:
            return False, f"unknown place '{name}'"
        if not self.nav.wait_for_server(timeout_sec=10):
            return False, 'Nav2 not running (/navigate_to_pose has no server)'
        goal = self.Goal()
        goal.pose.header.frame_id = 'map'
        goal.pose.header.stamp = self.node.get_clock().now().to_msg()
        goal.pose.pose.position.x, goal.pose.pose.position.y = float(place['x']), float(place['y'])
        goal.pose.pose.orientation.z = math.sin(place['yaw'] / 2)
        goal.pose.pose.orientation.w = math.cos(place['yaw'] / 2)
        try:
            handle = self._wait(self.nav.send_goal_async(goal), 10)
            if not handle or not handle.accepted:
                return False, 'Nav2 rejected the goal'
            result = self._wait(handle.get_result_async(), timeout)
        except KeyboardInterrupt:
            self.cancel_all()
            raise
        if result is None:
            self.cancel_all()
            return False, f'timed out after {timeout:.0f} s, goal cancelled'
        if result.status == GoalStatus.STATUS_SUCCEEDED:
            return True, 'arrived'
        return False, {GoalStatus.STATUS_ABORTED: 'Nav2 aborted (no path, or stuck)',
                       GoalStatus.STATUS_CANCELED: 'cancelled (stop pressed)'}.get(result.status, f'failed (status {result.status})')

    def cancel_all(self):
        """Cancel every Nav2 goal (empty request = all goals)."""
        from action_msgs.srv import CancelGoal
        if self.cancel_cli.wait_for_service(timeout_sec=2):
            self._wait(self.cancel_cli.call_async(CancelGoal.Request()), 2)


class FakeRobot:
    """No ROS: places in a YAML file, go_to always arrives, frame from an image file."""

    def __init__(self, places_yaml, image=None):
        self.path, self.image = places_yaml, image
        self._pose = (0.0, 0.0, 0.0)

    def places(self):
        return P.load(self.path)

    def pose(self):
        return self._pose

    def save_place(self, name):
        places = self.places()
        places[name] = {'x': self._pose[0], 'y': self._pose[1], 'yaw': self._pose[2]}
        P.store(self.path, places)
        return True, f'saved {name}'

    def go_to(self, name):
        pl = self.places().get(name)
        if not pl:
            return False, f"unknown place '{name}'"
        self._pose = (pl['x'], pl['y'], pl['yaw'])
        return True, 'arrived'

    def cancel_all(self):
        pass

    def frame(self):
        if self.image and os.path.exists(self.image):
            with open(self.image, 'rb') as f:
                return f.read()
        return None
