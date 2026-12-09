import math
import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import ParameterDescriptor, FloatingPointRange
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Point
from project_msgs.msg import Error


# Parameter table: (default_value, description, min_value, max_value)
# String parameters use None for range limits
PARAM_INFO = {
    'odom_topic':     ('/odom',         'Input odometry topic name', None, None),
    'target_topic':   ('/target_point', 'Input target waypoint topic name', None, None),
    'error_topic':    ('/error',        'Output tracking error topic name', None, None),
    'goal_tolerance': (0.03,            'Distance threshold to consider the goal reached in meters', 0.001, 1.0),
}


class PointError(Node):

    def __init__(self):
        super().__init__('point_error')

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

        self.desired_point = None

        # ROS 2 Publishers and Subscribers configured via parameters
        self.publisher_ = self.create_publisher(
            Error, self.get_parameter('error_topic').value, 10
        )
        self.create_subscription(
            Point, self.get_parameter('target_topic').value,
            self.target_callback, 10
        )
        self.create_subscription(
            Odometry, self.get_parameter('odom_topic').value,
            self.odom_callback, 10
        )

    def compute_vector(self, point_a, point_b):
        #Returns the 2D displacement vector from point_a to point_b.
        return (point_b[0] - point_a[0], point_b[1] - point_a[1])

    def compute_heading(self, q):
        #Returns the 2D unit direction vector representing the robot's heading.
        yaw = math.atan2(
            2.0 * (q.w * q.z + q.x * q.y),
            1.0 - 2.0 * (q.y * q.y + q.z * q.z)
        )
        return (math.cos(yaw), math.sin(yaw))

    def compute_angle_between_vectors(self, vector_a, vector_b):
        #Returns (sin, cos) of the signed angle from vector_a to vector_b.
        ax, ay = vector_a
        bx, by = vector_b
        norm = math.hypot(ax, ay) * math.hypot(bx, by)
        if norm == 0.0:
            return 0.0, 0.0
        # Cross product gives sin(theta), dot product gives cos(theta)
        return (ax * by - ay * bx) / norm, (ax * bx + ay * by) / norm

    def target_callback(self, msg: Point):
        #Stores the latest target waypoint coordinates.
        self.desired_point = (msg.x, msg.y)

    def odom_callback(self, msg: Odometry):
        #Computes and publishes linear and angular errors whenever odometry updates.
        error_msg = Error()  # Defaults to all zeros (stop command)

        if self.desired_point is not None:
            position = msg.pose.pose.position
            to_target = self.compute_vector(
                (position.x, position.y), self.desired_point
            )
            distance = math.hypot(*to_target)

            if distance > self.get_parameter('goal_tolerance').value:
                heading = self.compute_heading(msg.pose.pose.orientation)
                sin_a, cos_a = self.compute_angle_between_vectors(heading, to_target)

                # Clamp linear error to zero if the target is behind the robot (cos_a < 0),
                # forcing the robot to rotate in place before moving forward
                error_msg.error_linear = max(0.0, distance * cos_a)
                error_msg.error_angular_sen = sin_a
                error_msg.error_angular_cos = cos_a

        self.publisher_.publish(error_msg)


def main(args=None):
    rclpy.init(args=args)
    node = PointError()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()