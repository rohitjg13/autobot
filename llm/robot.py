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
        from nav2_msgs.action import NavigateToPose, Spin, DriveOnHeading, BackUp
        from action_msgs.srv import CancelGoal
        from rclpy.signals import SignalHandlerOptions
        # no rclpy signal handlers: they shut ROS down on Ctrl-C/SIGTERM but leave the process running
        # (a killed dashboard kept serving with dead ROS), and Ctrl-C must still be able to cancel goals
        rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
        self.node = rclpy.create_node('autobot_llm')
        self.path = P.places_file(map_yaml)
        self._pose, self._frame, self._frame_t = None, None, 0.0
        # AMCL publishes transient-local: the last pose arrives even if the robot is standing still
        self.node.create_subscription(PoseWithCovarianceStamped, '/amcl_pose', self._on_pose,
                                      QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.node.create_subscription(CompressedImage, CAMERA_TOPIC, self._on_frame, qos_profile_sensor_data)
        # Nav2 actions: go to a pose, plus behavior_server's relative moves (odom-based: they work even
        # when not localized; speeds/limits come from behavior_server in mac/config/nav2_params.yaml)
        self.acts = {n: ActionClient(self.node, t, '/' + n) for n, t in [
            ('navigate_to_pose', NavigateToPose), ('spin', Spin), ('drive_on_heading', DriveOnHeading), ('backup', BackUp)]}
        self.cancel_clis = [self.node.create_client(CancelGoal, f'/{n}/_action/cancel_goal') for n in self.acts]
        self.types = {'navigate_to_pose': NavigateToPose, 'spin': Spin, 'drive_on_heading': DriveOnHeading, 'backup': BackUp}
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

    def _run(self, action, goal, timeout):
        """Send a Nav2 action goal and wait. Returns (ok, message)."""
        from action_msgs.msg import GoalStatus
        client = self.acts[action]
        if not client.wait_for_server(timeout_sec=10):
            return False, f'Nav2 not running (/{action} has no server)'
        try:
            handle = self._wait(client.send_goal_async(goal), 10)
            if not handle or not handle.accepted:
                return False, f'Nav2 rejected the {action} goal'
            result = self._wait(handle.get_result_async(), timeout)
        except KeyboardInterrupt:
            self.cancel_all()
            raise
        if result is None:
            self.cancel_all()
            return False, f'timed out after {timeout:.0f} s, cancelled'
        if result.status == GoalStatus.STATUS_SUCCEEDED:
            return True, 'done'
        return False, {GoalStatus.STATUS_ABORTED: 'Nav2 aborted (no path, obstacle, or stuck)',
                       GoalStatus.STATUS_CANCELED: 'cancelled (stop pressed)'}.get(result.status, f'failed (status {result.status})')

    @staticmethod
    def _secs(t):
        from builtin_interfaces.msg import Duration
        return Duration(sec=int(t))

    def go_to(self, name, timeout=180.0):
        place = self.places().get(name)
        if not place:
            return False, f"unknown place '{name}'"
        goal = self.types['navigate_to_pose'].Goal()
        goal.pose.header.frame_id = 'map'
        goal.pose.header.stamp = self.node.get_clock().now().to_msg()
        goal.pose.pose.position.x, goal.pose.pose.position.y = float(place['x']), float(place['y'])
        goal.pose.pose.orientation.z = math.sin(place['yaw'] / 2)
        goal.pose.pose.orientation.w = math.cos(place['yaw'] / 2)
        ok, msg = self._run('navigate_to_pose', goal, timeout)
        return ok, 'arrived' if ok else msg

    def turn(self, degrees):
        """Turn in place; positive = left (counter-clockwise)."""
        goal = self.types['spin'].Goal(target_yaw=math.radians(degrees), time_allowance=self._secs(20))
        ok, msg = self._run('spin', goal, 30)
        return ok, f'turned {degrees:+.0f} deg' if ok else msg

    def move(self, meters, speed=0.35):
        """Drive straight; positive = forward, negative = back. speed >= ~0.28 m/s or the motors stall."""
        from geometry_msgs.msg import Point
        kind = 'drive_on_heading' if meters > 0 else 'backup'  # BackUp takes positive distance/speed
        goal = self.types[kind].Goal(target=Point(x=abs(meters)), speed=speed,
                                     time_allowance=self._secs(abs(meters) / speed * 3 + 5))
        ok, msg = self._run(kind, goal, abs(meters) / speed * 3 + 15)
        return ok, f'moved {meters:+.2f} m' if ok else msg

    def cancel_all(self):
        """Cancel every Nav2 goal: navigation and turn/move (empty request = all goals)."""
        from action_msgs.srv import CancelGoal
        for cli in self.cancel_clis:
            if cli.service_is_ready():
                self._wait(cli.call_async(CancelGoal.Request()), 2)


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

    def turn(self, degrees):
        x, y, yaw = self._pose
        self._pose = (x, y, yaw + math.radians(degrees))
        return True, f'turned {degrees:+.0f} deg'

    def move(self, meters):
        x, y, yaw = self._pose
        self._pose = (x + meters * math.cos(yaw), y + meters * math.sin(yaw), yaw)
        return True, f'moved {meters:+.2f} m'

    def cancel_all(self):
        pass

    def frame(self):
        if self.image and os.path.exists(self.image):
            with open(self.image, 'rb') as f:
                return f.read()
        return None
