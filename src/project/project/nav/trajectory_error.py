import math

import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Point
from project_msgs.msg import Error


class PointError(Node):

    def __init__(self):
        super().__init__('point_error')
        self.declare_parameter('odom_topic', '/odom')
        self.declare_parameter('target_topic', '/target_point')
        self.declare_parameter('error_topic', '/error')
        self.declare_parameter('goal_tolerance', 0.03)  # m

        self.desired_point = None

        self.publisher_ = self.create_publisher(
            Error, self.get_parameter('error_topic').value, 10)
        self.create_subscription(
            Point, self.get_parameter('target_topic').value,
            self.target_callback, 10)
        self.create_subscription(
            Odometry, self.get_parameter('odom_topic').value,
            self.odom_callback, 10)

    def compute_vector(self, point_a, point_b):
        return (point_b[0] - point_a[0], point_b[1] - point_a[1])

    def compute_heading(self, q):
        """Vetor unitário que indica para onde o robô aponta."""
        yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                         1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        return (math.cos(yaw), math.sin(yaw))

    def compute_angle_between_vectors(self, vector_a, vector_b):
        """Retorna (seno, cosseno) do ângulo de vector_a até vector_b."""
        ax, ay = vector_a
        bx, by = vector_b
        norm = math.hypot(ax, ay) * math.hypot(bx, by)
        if norm == 0.0:
            return 0.0, 0.0
        return (ax * by - ay * bx) / norm, (ax * bx + ay * by) / norm

    def target_callback(self, msg: Point):
        self.desired_point = (msg.x, msg.y)

    def odom_callback(self, msg: Odometry):
        error_msg = Error()  # tudo zero = parar

        if self.desired_point is not None:
            position = msg.pose.pose.position
            to_target = self.compute_vector((position.x, position.y),
                                            self.desired_point)
            distance = math.hypot(*to_target)

            if distance > self.get_parameter('goal_tolerance').value:
                heading = self.compute_heading(msg.pose.pose.orientation)
                sin_a, cos_a = self.compute_angle_between_vectors(heading, to_target)

                # zero se o ponto está atrás: o robô gira antes de avançar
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