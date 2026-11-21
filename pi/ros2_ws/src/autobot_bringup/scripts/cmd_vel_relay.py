#!/usr/bin/env python3
"""/cmd_vel (Twist, from teleop / Nav2) -> /diff_drive_controller/cmd_vel (TwistStamped).
Jazzy's diff_drive_controller only accepts TwistStamped."""
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist, TwistStamped


def main():
    rclpy.init()
    node = Node('cmd_vel_relay')
    pub = node.create_publisher(TwistStamped, '/diff_drive_controller/cmd_vel', 10)

    def relay(msg):
        out = TwistStamped()
        out.header.stamp = node.get_clock().now().to_msg()
        out.header.frame_id = 'base_link'
        out.twist = msg
        pub.publish(out)

    node.create_subscription(Twist, '/cmd_vel', relay, 10)
    rclpy.spin(node)


if __name__ == '__main__':
    main()
