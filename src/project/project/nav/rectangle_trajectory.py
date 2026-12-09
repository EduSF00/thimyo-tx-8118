import math

import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import FloatingPointRange, ParameterDescriptor
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Point

# Parameters that can be changed while the robot is running
# name: (default value, description, lowest value, highest value)
# Refuses any value outside the limits (when numeric)
PARAM_INFO = {
    'width':     (1.0,  'Length (m) of the rectangle side ahead of the robot', 0.05, 10.0),
    'height':    (0.5,  'Length (m) of the perpendicular side of the rectangle', 0.05, 10.0),
    'spacing':   (0.10, 'Maximum distance (m) between consecutive target points', 0.01, 2.0),
    'turn_left': (True, 'Direction of the turn (True = left, False = right)', None, None),
    'tolerance': (0.05, 'Distance threshold (m) to advance to the next target point', 0.01, 1.0),
}


def yaw_from_quaternion(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class RectangleTrajectory(Node):

    def __init__(self):
        super().__init__('rectangle_trajectory')

        for name, (default, description, low, high) in PARAM_INFO.items():
            if isinstance(default, bool):
                descriptor = ParameterDescriptor(description=description)
            else:
                descriptor = ParameterDescriptor(
                    description=description,
                    floating_point_range=[FloatingPointRange(from_value=low, to_value=high, step=0.0)],
                )
            self.declare_parameter(name, default, descriptor)

        self.points = []
        self.index = 0

        self.pub = self.create_publisher(Point, '/target_point', 10)
        self.create_subscription(Odometry, '/odom', self.odom_callback, 10)
        self.create_timer(0.1, self.publish_target)

    def param(self, name):
        #Returns the current value of a parameter (always up to date)
        return self.get_parameter(name).value

    def create_rectangle(self, x0, y0, yaw0):
        #Retângulo com um canto na posição e orientação iniciais do robô
        width = self.param('width')
        height = self.param('height')
        spacing = self.param('spacing')
        side = 1.0 if self.param('turn_left') else -1.0

        #Cantos no referencial do robô (x à frente, y à esquerda)
        corners = [(0.0, 0.0),
                   (width, 0.0),
                   (width, side * height),
                   (0.0, side * height),
                   (0.0, 0.0)]

        # Divide cada lado em pontos intermediários
        local_points = []
        for (ax, ay), (bx, by) in zip(corners, corners[1:]):
            steps = max(1, math.ceil(math.hypot(bx - ax, by - ay) / spacing))
            for k in range(1, steps + 1):
                t = k / steps
                local_points.append((ax + t * (bx - ax), ay + t * (by - ay)))

        # Converte para o referencial da odometria
        c, s = math.cos(yaw0), math.sin(yaw0)
        return [(x0 + c * x - s * y, y0 + s * x + c * y)
                for x, y in local_points]

    def odom_callback(self, msg: Odometry):
        position = msg.pose.pose.position

        if not self.points:
            yaw = yaw_from_quaternion(msg.pose.pose.orientation)
            self.points = self.create_rectangle(position.x, position.y, yaw)

        tx, ty = self.points[self.index]
        distance = math.hypot(tx - position.x, ty - position.y)

        if distance < self.param('tolerance'):
            # Depois do último ponto, volta ao primeiro
            self.index = (self.index + 1) % len(self.points)
            self.publish_target()

    def publish_target(self):
        if self.points:
            x, y = self.points[self.index]
            self.pub.publish(Point(x=x, y=y))


def main(args=None):
    rclpy.init(args=args)
    node = RectangleTrajectory()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()