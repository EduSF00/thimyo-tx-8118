import math

import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Point


def yaw_from_quaternion(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class Trajectory(Node):

    def __init__(self):
        super().__init__('trajectory')
        self.declare_parameter('radius', 0.3)      # m
        self.declare_parameter('num_points', 36)   # pontos por volta
        self.declare_parameter('laps', 1)
        self.declare_parameter('tolerance', 0.05)  # m, para trocar de ponto

        self.points = []
        self.index = 0

        self.pub = self.create_publisher(Point, '/target_point', 10)
        self.create_subscription(Odometry, '/odom', self.odom_callback, 10)
        self.create_timer(0.1, self.publish_target)

    def create_circle(self, x0, y0, yaw0):
        """Círculo que começa na posição do robô, girando para a esquerda."""
        r = self.get_parameter('radius').value
        n = self.get_parameter('num_points').value
        c, s = math.cos(yaw0), math.sin(yaw0)

        points = []
        for k in range(1, n + 1):
            a = 2.0 * math.pi * k / n
            lx = r * math.sin(a)           # à frente do robô
            ly = r * (1.0 - math.cos(a))   # à esquerda do robô
            points.append((x0 + c * lx - s * ly, y0 + s * lx + c * ly))
        return points

    def odom_callback(self, msg: Odometry):
        pos = msg.pose.pose.position

        if not self.points:
            yaw = yaw_from_quaternion(msg.pose.pose.orientation)
            self.points = self.create_circle(pos.x, pos.y, yaw)

        tx, ty = self.points[self.index]
        reached = math.hypot(tx - pos.x, ty - pos.y) < self.get_parameter('tolerance').value
        if reached:
            self.index = (self.index + 1) % len(self.points)
            self.publish_target()

    def publish_target(self):
        if self.points:
            x, y = self.points[self.index]
            self.pub.publish(Point(x=x, y=y))


def main(args=None):
    rclpy.init(args=args)
    node = Trajectory()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()