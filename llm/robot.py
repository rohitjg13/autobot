"""The robot as the LLM sees it: named places, go_to, current pose, one camera frame.
Real robot = ROS 2 (Nav2 + AMCL + camera_ros), reusing mac/scripts/places.py.
FakeRobot = same interface with no ROS, for testing the agent with the robot off."""
import math, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'mac', 'scripts'))
import places as P  # noqa: E402  (load/store/places_file/go_to/current_pose/wait_for)

CAMERA_TOPIC = os.environ.get('AUTOBOT_CAMERA_TOPIC', '/camera/image_raw/compressed')


def nearest(places, pose, max_dist=1.5):
    """Name of the saved place closest to pose (x, y, yaw), or None if none within max_dist m."""
    if not pose or not places:
        return None
    name, pl = min(places.items(), key=lambda kv: math.dist((kv[1]['x'], kv[1]['y']), pose[:2]))
    return name if math.dist((pl['x'], pl['y']), pose[:2]) <= max_dist else None


class Robot:
    def __init__(self, map_yaml='~/maps/room.yaml'):
        import rclpy
        rclpy.init()
        from rclpy.qos import QoSProfile, DurabilityPolicy
        from geometry_msgs.msg import PoseWithCovarianceStamped
        self.rclpy, self.node = rclpy, rclpy.create_node('autobot_llm')
        self.path = P.places_file(map_yaml)
        # keep the latest AMCL pose (transient-local: the last one arrives even if the robot is still);
        # asking per call cost a 10 s wait whenever Nav2 wasn't running
        self._pose = None
        self.node.create_subscription(
            PoseWithCovarianceStamped, '/amcl_pose', self._on_pose,
            QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))

    def _on_pose(self, m):
        p = m.pose.pose
        self._pose = (p.position.x, p.position.y, P.yaw_of(p.orientation))

    def places(self):
        return P.load(self.path)

    def pose(self):
        """(x, y, yaw) in map, or None if AMCL isn't running/localized."""
        for _ in range(5):  # take any pending /amcl_pose
            self.rclpy.spin_once(self.node, timeout_sec=0.02)
        return self._pose

    def save_place(self, name):
        pose = self.pose()
        if not pose:
            return False, 'no pose: is navigation running and the robot localized?'
        places = self.places()
        places[name] = {'x': round(pose[0], 3), 'y': round(pose[1], 3), 'yaw': round(pose[2], 3)}
        P.store(self.path, places)
        return True, f'saved {name} at x={pose[0]:.2f} y={pose[1]:.2f}'

    def go_to(self, name):
        places = self.places()
        if name not in places:
            return False, f"unknown place '{name}'"
        try:
            return P.go_to(self.node, places[name])
        except KeyboardInterrupt:
            self.cancel_all()
            raise

    def cancel_all(self):
        """Cancel every Nav2 goal (Ctrl-C would otherwise leave the robot driving)."""
        import rclpy
        from action_msgs.srv import CancelGoal
        cli = self.node.create_client(CancelGoal, '/navigate_to_pose/_action/cancel_goal')
        if cli.wait_for_service(timeout_sec=2):
            rclpy.spin_until_future_complete(self.node, cli.call_async(CancelGoal.Request()), timeout_sec=2)

    def frame(self):
        """Latest camera frame as JPEG bytes, or None (camera off: robot.launch.py camera:=true)."""
        from rclpy.qos import qos_profile_sensor_data
        from sensor_msgs.msg import CompressedImage
        m = P.wait_for(self.node, CompressedImage, CAMERA_TOPIC, qos_profile_sensor_data, 3)
        return bytes(m.data) if m else None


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

    def frame(self):
        if self.image and os.path.exists(self.image):
            with open(self.image, 'rb') as f:
                return f.read()
        return None
