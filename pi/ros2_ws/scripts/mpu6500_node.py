#!/usr/bin/env python3
"""MPU6500 -> sensor_msgs/Imu on /imu/data_raw (I2C bus 1, addr 0x68).
Run: python3 mpu6500_node.py   |  self-check: python3 mpu6500_node.py --test
ponytail: raw accel/gyro only, no orientation; add imu_filter_madgwick if you need orientation.
"""
import struct, sys, math

BUS = 1
ADDRS = (0x68, 0x69)                        # 0x69 when the board's AD0 pin is high

def open_imu():
    """Find the MPU on the bus, wake it; returns (bus, addr)."""
    from smbus2 import SMBus
    bus = SMBus(BUS)
    for addr in ADDRS:
        try:
            bus.read_byte_data(addr, 0x75)
        except OSError:
            continue
        bus.write_byte_data(addr, 0x6B, 0x01)    # wake, PLL clock
        bus.write_byte_data(addr, 0x1A, 0x03)    # DLPF ~41 Hz
        return bus, addr
    raise OSError(f"no MPU at {[hex(a) for a in ADDRS]} on I2C bus {BUS}")
ACC_LSB, GYR_LSB = 16384.0, 131.0          # default ranges: +-2g, +-250 dps
G = 9.80665
# calibration knobs: still-sensor 10 s average, 2026-11-20 (gyro rad/s, accel m/s^2)
GYRO_BIAS = (-0.03360, -0.02656, 0.00934)
# ponytail: x/y bias assumes level mounting (tilt reads as offset); z = mean - G.
# single-orientation cal can't separate z scale from offset; do 6-position cal if it matters.
ACC_BIAS = (0.44574, -0.37778, 1.32651)
# gyro noise variance (rad/s)^2 for the EKF; 0 would make robot_localization trust the gyro absolutely.
# ponytail: guessed (~0.02 rad/s std), measure from a still log if yaw drifts
GYRO_VAR = 0.0004

def convert(raw14):
    ax, ay, az, _t, gx, gy, gz = struct.unpack('>7h', bytes(raw14))
    acc = tuple(v / ACC_LSB * G - b for v, b in zip((ax, ay, az), ACC_BIAS))
    gyr = tuple(math.radians(v / GYR_LSB) - b for v, b in zip((gx, gy, gz), GYRO_BIAS))
    return acc, gyr

def startup_gyro_bias(bus, addr, n=200):
    """Average 2 s of gyro at start (robot must be still). The bias shifts after a re-wire / power
    cycle (0.13 deg/s residual skewed maps 2026-11-23). Moving (peak-to-peak > 0.1 rad/s) -> keep the constants."""
    import time
    s = []
    for _ in range(n):
        try:
            s.append(convert(bus.read_i2c_block_data(addr, 0x3B, 14))[1])
        except OSError:
            pass
        time.sleep(0.01)
    if len(s) < n // 2:
        return GYRO_BIAS
    mean = [sum(v[i] for v in s) / len(s) for i in range(3)]
    spread = max(max(v[i] for v in s) - min(v[i] for v in s) for i in range(3))
    if spread > 0.1:                          # peak-to-peak; still sensor is ~0.04
        print(f'gyro bias: robot moving at start (spread {spread:.3f}), using stored bias', flush=True)
        return GYRO_BIAS
    bias = tuple(b + m for b, m in zip(GYRO_BIAS, mean))
    print(f'gyro bias measured: {bias}', flush=True)
    return bias

def main():
    import rclpy
    from rclpy.node import Node
    from sensor_msgs.msg import Imu
    global GYRO_BIAS
    bus, ADDR = open_imu()
    GYRO_BIAS = startup_gyro_bias(bus, ADDR)

    rclpy.init()
    node = Node('mpu6500')
    pub = node.create_publisher(Imu, 'imu/data_raw', 10)
    frame = node.declare_parameter('frame_id', 'imu_link').value

    def tick():
        nonlocal bus, ADDR
        try:
            acc, gyr = convert(bus.read_i2c_block_data(ADDR, 0x3B, 14))
        except OSError:                       # motor noise / loose wire glitches the bus: skip, re-wake
            node.get_logger().warn('IMU read failed, re-opening', throttle_duration_sec=2.0)
            try:
                bus.close(); bus, ADDR = open_imu()
            except OSError:
                pass
            return
        m = Imu()
        m.header.stamp = node.get_clock().now().to_msg()
        m.header.frame_id = frame
        m.orientation_covariance[0] = -1.0    # no orientation
        m.angular_velocity_covariance[0] = m.angular_velocity_covariance[4] = m.angular_velocity_covariance[8] = GYRO_VAR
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
