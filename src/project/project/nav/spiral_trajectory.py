import math

import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import ParameterDescriptor, FloatingPointRange
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Point


# Parameter table: (default_value, description, min_value, max_value)
# Boolean parameters use None for range limits
PARAM_INFO = {
    'growth':    (0.30, 'Radius increase per full revolution in meters', 0.01, 5.0),
    'turns':     (3.0,  'Number of spiral turns until completion', 0.5, 20.0),
    'spacing':   (0.10, 'Arc-length distance between consecutive waypoints in meters', 0.01, 1.0),
    'turn_left': (True, 'Direction of rotation (True = counter-clockwise/left, False = clockwise/right)', None, None),
    'tolerance': (0.05, 'Distance threshold to advance to the next waypoint in meters', 0.01, 1.0),
}


def yaw_from_quaternion(q):
    #Extracts the yaw angle (rotation around Z-axis) from a quaternion.
    return math.atan2(
        2.0 * (q.w * q.z + q.x * q.y),
        1.0 - 2.0 * (q.y * q.y + q.z * q.z)
    )


class SpiralTrajectory(Node):

    def __init__(self):
        super().__init__('spiral_trajectory')

        # Declare all parameters with descriptions and floating-point limits using PARAM_INFO
        for name, (default, description, low, high) in PARAM_INFO.items():
            if isinstance(default, float):
                descriptor = ParameterDescriptor(
                    description=description,
                    floating_point_range=[
                        FloatingPointRange(from_value=low, to_value=high, step=0.0)
                    ]
                )
            else:
                descriptor = ParameterDescriptor(description=description)

            self.declare_parameter(name, default, descriptor)

        # Trajectory state variables
        self.points = []
        self.index = 0
        self.finished = False

        # ROS 2 Publishers, Subscribers, and Timers
        self.pub = self.create_publisher(Point, '/target_point', 10)
        self.create_subscription(Odometry, '/odom', self.odom_callback, 10)
        self.create_timer(0.1, self.publish_target)

    def create_spiral(self, x0, y0, yaw0):
        # Generates an Archimedean spiral (r = b * theta) starting at the robot's
        # initial pose (x0, y0, yaw0) and expanding outward in front of the robot.
        
        growth = self.get_parameter('growth').value
        turns = self.get_parameter('turns').value
        spacing = self.get_parameter('spacing').value
        side = 1.0 if self.get_parameter('turn_left').value else -1.0

        b = growth / (2.0 * math.pi)
        theta_max = 2.0 * math.pi * turns
        c, s = math.cos(yaw0), math.sin(yaw0)

        points = []
        theta = 0.0
        while theta < theta_max:
            r = b * theta
            # ds = sqrt(r^2 + b^2) * dtheta: keeps arc-length spacing constant between points
            theta = min(theta + spacing / math.hypot(r, b), theta_max)
            r = b * theta

            # Local coordinates relative to the robot's initial heading
            lx = r * math.cos(theta)          # Forward axis
            ly = side * r * math.sin(theta)   # Lateral axis (left or right)

            # Transform local coordinates to global frame
            points.append((x0 + c * lx - s * ly, y0 + s * lx + c * ly))

        return points

    def odom_callback(self, msg: Odometry):
        # Updates the active waypoint based on the robot's current odometry.
        position = msg.pose.pose.position

        # Generate the spiral on the first odometry message received
        if not self.points:
            yaw = yaw_from_quaternion(msg.pose.pose.orientation)
            self.points = self.create_spiral(position.x, position.y, yaw)

        if self.finished:
            return

        # Compute Euclidean distance to the current target waypoint
        tx, ty = self.points[self.index]
        distance = math.hypot(tx - position.x, ty - position.y)

        # Advance to the next waypoint if within tolerance
        if distance < self.get_parameter('tolerance').value:
            if self.index < len(self.points) - 1:
                self.index += 1
                self.publish_target()
            else:
                self.finished = True
                self.get_logger().info('Trajectory completed')

    def publish_target(self):
        # Publishes the current target waypoint to /target_point.
        if self.points:
            x, y = self.points[self.index]
            self.pub.publish(Point(x=x, y=y))


def main(args=None):
    rclpy.init(args=args)
    node = SpiralTrajectory()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()