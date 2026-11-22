#!/usr/bin/env python3
"""/cmd_vel (Twist, from teleop / Nav2) -> /diff_drive_controller/cmd_vel (TwistStamped).
Jazzy's diff_drive_controller only accepts TwistStamped.

Heading hold: skid steer drifts (wheels slip unevenly), so while a command is "straight"
(angular.z == 0, linear.x != 0) the relay steers to keep the gyro heading it had when the
straight command began. The heading is kept through short stops (<3 s; the hook a stop leaves is
corrected on the next straight drive); a turn command or a longer pause releases it. Param heading_hold:=false disables."""
import sys
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist, TwistStamped
from sensor_msgs.msg import Imu

K = 4.0          # rad/s of correction per rad of heading error (2.0 let forward drift 9 deg in 1.5 s)
CMD_TIMEOUT = 0.8  # s without /cmd_vel -> stop. > macOS key-repeat delay, so holding a key is smooth
FORGET = 3.0     # s without /cmd_vel -> drop the held heading (a stale target turned the robot ~50 deg)
MAX_WZ = 0.8    # cap; at 0.4 m/s this is ±0.10 m/s per side, slow side stays above the ~0.27 m/s stall


class Hold:
    def __init__(self):
        self.yaw, self.target = 0.0, None

    def correct(self, vx, wz):
        """Angular command to send for (vx, wz)."""
        if wz != 0.0:
            self.target = None
            return wz
        if vx == 0.0:                         # stopped: can't fix small errors on the spot (stall), keep target
            return 0.0
        if self.target is None:
            self.target = self.yaw
        return max(-MAX_WZ, min(MAX_WZ, K * (self.target - self.yaw)))


def main():
    rclpy.init()
    node = Node('cmd_vel_relay')
    enabled = node.declare_parameter('heading_hold', True).value
    pub = node.create_publisher(TwistStamped, '/diff_drive_controller/cmd_vel', 10)
    hold, last = Hold(), [None]

    def imu(m):                               # integrate gyro z (bias already removed by the IMU node)
        t = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        if last[0] is not None and 0 < t - last[0] < 0.1:
            hold.yaw += m.angular_velocity.z * (t - last[0])
        last[0] = t

    # Republish the latest command at 30 Hz so the hold keeps steering between messages
    # (keyboard teleop sends one per key repeat, with gaps up to ~0.5 s). No command for
    # CMD_TIMEOUT s -> one explicit stop, then silence (diff_drive's own timeout as backup).
    cmd, stamp, stopped = [Twist()], [0.0], [True]
    now = lambda: node.get_clock().now().nanoseconds * 1e-9

    def receive(msg):
        if now() - stamp[0] > FORGET:         # long pause: gyro drift has moved "straight", start fresh
            hold.target = None
        cmd[0], stamp[0], stopped[0] = msg, now(), False

    def tick():
        if stopped[0]:
            return
        m = cmd[0]
        if now() - stamp[0] > CMD_TIMEOUT:
            m, stopped[0] = Twist(), True
        out = TwistStamped()
        out.header.stamp = node.get_clock().now().to_msg()
        out.header.frame_id = 'base_link'
        out.twist.linear.x = m.linear.x
        out.twist.angular.z = hold.correct(m.linear.x, m.angular.z) if enabled else m.angular.z
        pub.publish(out)

    node.create_subscription(Imu, '/imu/data_raw', imu, 50)
    node.create_subscription(Twist, '/cmd_vel', receive, 10)
    node.create_timer(1 / 30, tick)
    rclpy.spin(node)


if __name__ == '__main__':
    if '--test' in sys.argv:
        h = Hold()
        assert h.correct(0.4, 0.0) == 0.0          # starts holding the current heading
        h.yaw = -0.1                               # drifted right 0.1 rad
        assert abs(h.correct(0.4, 0.0) - 0.4) < 1e-9   # steer left
        h.yaw = -1.0
        assert h.correct(0.4, 0.0) == MAX_WZ       # capped
        assert h.correct(0.4, 2.3) == 2.3 and h.target is None   # turning releases
        h.yaw = 5.0
        assert h.correct(-0.4, 0.0) == 0.0         # new hold at the new heading (reverse too)
        h.yaw = 4.9
        assert h.correct(0.0, 0.0) == 0.0 and h.target == 5.0    # stop keeps the target
        assert abs(h.correct(0.4, 0.0) - 0.4) < 1e-9            # and corrects on the next drive
        print('ok')
    else:
        main()
