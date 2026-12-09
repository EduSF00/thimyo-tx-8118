import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import FloatingPointRange, ParameterDescriptor
from geometry_msgs.msg import Twist
from std_msgs.msg import Float64

PERIOD = 0.05     # s (20 Hz)
TIMEOUT = 1.0     # s sem um dos controladores -> para o robô

# Parameters that can be changed while the robot is running
# name: (default value, description, lowest value, highest value)
# Refuses any value outside the limits
PARAM_INFO = {
    'publish_period': (PERIOD,  'Publishing period (s) for the combined cmd_vel Twist message', 0.01, 1.0),
    'msg_timeout':    (TIMEOUT, 'Maximum age (s) of linear and angular commands before zeroing output', 0.05, 10.0),
}


class CmdVelMux(Node):

    def __init__(self):
        super().__init__('cmd_vel_mux')

        for name, (default, description, low, high) in PARAM_INFO.items():
            self.declare_parameter(
                name,
                default,
                ParameterDescriptor(
                    description=description,
                    floating_point_range=[FloatingPointRange(from_value=low, to_value=high, step=0.0)],
                ),
            )

        self.linear = 0.0
        self.angular = 0.0
        self.linear_time = None
        self.angular_time = None

        self.cmd_pub = self.create_publisher(Twist, 'cmd_vel', 10)
        self.create_subscription(Float64, 'cmd_linear', self.linear_callback, 10)
        self.create_subscription(Float64, 'cmd_angular', self.angular_callback, 10)
        self.create_timer(self.param('publish_period'), self.publish_cmd)

    def param(self, name):
        return float(self.get_parameter(name).value)

    def linear_callback(self, msg):
        self.linear = msg.data
        self.linear_time = self.get_clock().now()

    def angular_callback(self, msg):
        self.angular = msg.data
        self.angular_time = self.get_clock().now()

    def is_fresh(self, stamp):
        if stamp is None:
            return False
        return (self.get_clock().now() - stamp).nanoseconds / 1e9 <= self.param('msg_timeout')

    def publish_cmd(self):
        cmd = Twist()
        if self.is_fresh(self.linear_time) and self.is_fresh(self.angular_time):
            cmd.linear.x = self.linear
            cmd.angular.z = self.angular
        self.cmd_pub.publish(cmd)


def main(args=None):
    rclpy.init(args=args)
    node = CmdVelMux()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()