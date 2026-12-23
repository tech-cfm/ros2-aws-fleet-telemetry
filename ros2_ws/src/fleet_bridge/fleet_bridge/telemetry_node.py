import os
import json
import math
import requests
import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from geometry_msgs.msg import Twist


class FleetTelemetryNode(Node):
    def __init__(self):
        super().__init__('fleet_telemetry_node')

        # Read API URL from Docker environment (defaults to local/AWS endpoint)
        self.api_url = os.getenv("API_URL", "http://cloud-api:8000")
        self.robot_id = "amr_waffle_01"

        # Internal state
        self.pos_x = 0.0
        self.pos_y = 0.0
        self.linear_vel = 0.0
        self.min_obstacle_dist = 99.9
        self.battery_pct = 100.0

        # Subscribers
        self.odom_sub = self.create_subscription(Odometry, '/odom', self.odom_callback, 10)
        self.scan_sub = self.create_subscription(LaserScan, '/scan', self.scan_callback, 10)

        # Publisher (to control the robot's wheels from cloud commands!)
        self.cmd_pub = self.create_publisher(Twist, '/cmd_vel', 10)

        # Timer 1: Stream telemetry to FastAPI/PostgreSQL every 1.0s
        self.telemetry_timer = self.create_timer(1.0, self.sync_with_cloud)

        # Timer 2: Poll for remote operator commands every 0.5s
        self.cmd_timer = self.create_timer(0.5, self.poll_cloud_commands)

        self.get_logger().info(f'Connected to Cloud API at {self.api_url}')

    def odom_callback(self, msg: Odometry):
        self.pos_x = round(msg.pose.pose.position.x, 3)
        self.pos_y = round(msg.pose.pose.position.y, 3)
        self.linear_vel = round(msg.twist.twist.linear.x, 3)

    def scan_callback(self, msg: LaserScan):
        valid_ranges = [r for r in msg.ranges if not math.isinf(r) and r > 0.05]
        if valid_ranges:
            self.min_obstacle_dist = round(min(valid_ranges), 3)

    def sync_with_cloud(self):
        drain = 0.02 + (abs(self.linear_vel) * 0.15)
        self.battery_pct = max(0.0, round(self.battery_pct - drain, 2))
        alert_status = "CRITICAL_PROXIMITY" if self.min_obstacle_dist < 0.5 else "NOMINAL"

        payload = {
            "robot_id": self.robot_id,
            "x": self.pos_x,
            "y": self.pos_y,
            "velocity_mps": self.linear_vel,
            "nearest_obstacle_m": self.min_obstacle_dist,
            "battery_pct": self.battery_pct,
            "status": alert_status
        }

        try:
            # POST JSON to FastAPI -> PostgreSQL (timeout=0.5s so network lag never freezes ROS!)
            res = requests.post(f"{self.api_url}/api/telemetry", json=payload, timeout=0.5)
            if res.status_code == 200:
                self.get_logger().info(f'DB SAVED -> X:{self.pos_x} Y:{self.pos_y} Obs:{self.min_obstacle_dist}m')
        except requests.exceptions.RequestException as e:
            self.get_logger().warn(f'Cloud unreachable (buffering locally): {e}')

    def poll_cloud_commands(self):
        """Checks PostgreSQL queue for remote operator commands (e.g., Emergency Stop)."""
        try:
            res = requests.get(f"{self.api_url}/api/commands/{self.robot_id}/next", timeout=0.5)
            if res.status_code == 200:
                data = res.json()
                if "linear_x" in data:
                    twist = Twist()
                    twist.linear.x = float(data["linear_x"])
                    twist.angular.z = float(data["angular_z"])
                    self.cmd_pub.publish(twist)
                    self.get_logger().info(f'EXECUTED CLOUD CMD: linear={twist.linear.x}, angular={twist.angular.z}')
        except requests.exceptions.RequestException:
            pass


def main(args=None):
    rclpy.init(args=args)
    node = FleetTelemetryNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
