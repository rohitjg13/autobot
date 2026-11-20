#!/usr/bin/env python3
"""MPU6500 -> sensor_msgs/Imu on /imu/data_raw (I2C bus 1, addr 0x68).
Run: python3 mpu6500_node.py   |  self-check: python3 mpu6500_node.py --test
ponytail: raw accel/gyro only, no orientation; add imu_filter_madgwick if you need orientation.
"""
import struct, sys, math

ADDR, BUS = 0x68, 1
ACC_LSB, GYR_LSB = 16384.0, 131.0          # default ranges: +-2g, +-250 dps
G = 9.80665
# calibration knobs: still-sensor 10 s average, 2026-11-20 (gyro rad/s, accel m/s^2)
GYRO_BIAS = (-0.03360, -0.02656, 0.00934)
# ponytail: x/y bias assumes level mounting (tilt reads as offset); z = mean - G.
# single-orientation cal can't separate z scale from offset; do 6-position cal if it matters.
ACC_BIAS = (0.44574, -0.37778, 1.32651)

def convert(raw14):
    ax, ay, az, _t, gx, gy, gz = struct.unpack('>7h', bytes(raw14))
    acc = tuple(v / ACC_LSB * G - b for v, b in zip((ax, ay, az), ACC_BIAS))
    gyr = tuple(math.radians(v / GYR_LSB) - b for v, b in zip((gx, gy, gz), GYRO_BIAS))
    return acc, gyr

def main():
    import rclpy
    from rclpy.node import Node
    from sensor_msgs.msg import Imu
    from smbus2 import SMBus

    bus = SMBus(BUS)
    who = bus.read_byte_data(ADDR, 0x75)
    if who not in (0x70, 0x71, 0x73, 0x68):
        print(f'warning: WHO_AM_I=0x{who:02x}, not an MPU6500?')
    bus.write_byte_data(ADDR, 0x6B, 0x01)    # wake, PLL clock
    bus.write_byte_data(ADDR, 0x1A, 0x03)    # DLPF ~41 Hz

    rclpy.init()
    node = Node('mpu6500')
    pub = node.create_publisher(Imu, 'imu/data_raw', 10)
    frame = node.declare_parameter('frame_id', 'imu_link').value

    def tick():
        acc, gyr = convert(bus.read_i2c_block_data(ADDR, 0x3B, 14))
        m = Imu()
        m.header.stamp = node.get_clock().now().to_msg()
        m.header.frame_id = frame
        m.orientation_covariance[0] = -1.0    # no orientation
        m.linear_acceleration.x, m.linear_acceleration.y, m.linear_acceleration.z = acc
        m.angular_velocity.x, m.angular_velocity.y, m.angular_velocity.z = gyr
        pub.publish(m)

    node.create_timer(1 / 100, tick)          # 100 Hz
    rclpy.spin(node)

if __name__ == '__main__':
    if '--test' in sys.argv:
        acc, gyr = convert(struct.pack('>7h', 0, 0, 16384, 0, 131, -131, 0))
        assert abs(acc[2] - (G - ACC_BIAS[2])) < 1e-6 and acc[0] == -ACC_BIAS[0]
        assert abs(gyr[0] - (math.radians(1) - GYRO_BIAS[0])) < 1e-9
        assert abs(gyr[1] - (-math.radians(1) - GYRO_BIAS[1])) < 1e-9
        print('ok')
    else:
        main()
