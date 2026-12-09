import math

import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import FloatingPointRange, IntegerRange, ParameterDescriptor
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Point

# Parameters that can be changed while the robot is running
# name: (default value, description, lowest value, highest value)
# Refuses any value outside the limits
PARAM_INFO = {
    'radius':     (0.3,  'Radius of the circular trajectory (m)', 0.05, 5.0),
    'num_points': (36,   'Number of target points generated per lap', 4, 360),
    'laps':       (1,    'Number of laps around the circle', 1, 100),
    'tolerance':  (0.05, 'Distance threshold (m) to advance to the next target point', 0.01, 1.0),
}


def yaw_from_quaternion(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class Trajectory(Node):

    def __init__(self):
        super().__init__('trajectory')

        for name, (default, description, low, high) in PARAM_INFO.items():
            if isinstance(default, int):
                descriptor = ParameterDescriptor(
                    description=description,
                    integer_range=[IntegerRange(from_value=low, to_value=high, step=1)],
                )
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

    def create_circle(self, x0, y0, yaw0):
        #Círculo que começa na posição do robô, girando para a esquerda
        r = self.param('radius')
        n = self.param('num_points')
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
        reached = math.hypot(tx - pos.x, ty - pos.y) < self.param('tolerance')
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