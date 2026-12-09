"""Publica em /target_point os pontos de uma trajetória em espiral."""

import math

import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Point


def yaw_from_quaternion(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class SpiralTrajectory(Node):

    def __init__(self):
        super().__init__('spiral_trajectory')
        self.declare_parameter('growth', 0.30)     # m, aumento do raio a cada volta
        self.declare_parameter('turns', 3.0)       # voltas até o fim da espiral
        self.declare_parameter('spacing', 0.10)    # m, distância entre pontos
        self.declare_parameter('turn_left', True)  # False = gira para a direita
        self.declare_parameter('tolerance', 0.05)  # m, para trocar de ponto

        self.points = []
        self.index = 0
        self.finished = False

        self.pub = self.create_publisher(Point, '/target_point', 10)
        self.create_subscription(Odometry, '/odom', self.odom_callback, 10)
        self.create_timer(0.1, self.publish_target)

    def create_spiral(self, x0, y0, yaw0):
        """
        Espiral de Arquimedes r = b * theta que começa na posição do robô
        (centro da espiral) e se abre para fora, com o robô saindo em frente.
        """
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
            # ds = sqrt(r² + b²) dtheta: mantém o espaçamento constante
            theta = min(theta + spacing / math.hypot(r, b), theta_max)
            r = b * theta

            lx = r * math.cos(theta)           # à frente do robô
            ly = side * r * math.sin(theta)    # à esquerda (ou direita)
            points.append((x0 + c * lx - s * ly, y0 + s * lx + c * ly))
        return points

    def odom_callback(self, msg: Odometry):
        position = msg.pose.pose.position

        if not self.points:
            yaw = yaw_from_quaternion(msg.pose.pose.orientation)
            self.points = self.create_spiral(position.x, position.y, yaw)

        if self.finished:
            return

        tx, ty = self.points[self.index]
        distance = math.hypot(tx - position.x, ty - position.y)

        if distance < self.get_parameter('tolerance').value:
            if self.index < len(self.points) - 1:
                self.index += 1
                self.publish_target()
            else:
                self.finished = True
                self.get_logger().info('Trajetória concluída')

    def publish_target(self):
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