import math
import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import FloatingPointRange, ParameterDescriptor
from project_msgs.msg import LineSensors, Error

SENSORS_TOPIC = '/line_sensors'
ERROR_TOPIC = '/error'

# Parameters that can be changed while the robot is running
# name: (default value, description, lowest value, highest value)
# Refuses any value outside the limits
PARAM_INFO = {
    'line_reference':       (0.0,   'Desired position of the line (0.0 = centered)', -1.0, 1.0),
    'follow_linear_error':  (0.05,  'Linear error sent while the line is detected (makes the robot advance)', 0.0, 1.0),
    'min_search_angle':     (0.12,  'If the last angle error is smaller than this (rad), the search uses search_spin_angle instead', 0.0, 3.14),
    'search_spin_angle':    (0.25,  'Angle (rad) used to spin in place when the last angle error was very small', 0.0, 3.14),
    'initial_search_angle': (-0.35, 'Angle (rad) used to search when no line has been seen yet', -3.14, 3.14),
    'log_period':           (0.5,   'Seconds between the explanatory messages in the terminal (0.0 = every message)', 0.0, 10.0),
}


class LineErrorNode(Node):

    def __init__(self):
        super().__init__('line_error')

        # Declares the parameters with description and limits
        # One loop declares all of them, using the PARAM_INFO table
        for name, (default, description, low, high) in PARAM_INFO.items():
            self.declare_parameter(
                name,
                default,
                ParameterDescriptor(
                    description=description,
                    floating_point_range=[FloatingPointRange(from_value=low, to_value=high, step=0.0)]
                )
            )

        self.last_angle_error = None

        self.publisher_ = self.create_publisher(Error, ERROR_TOPIC, 10)
        self.sensors_sub = self.create_subscription(
            LineSensors, SENSORS_TOPIC, self.sensors_callback, 10
        )

        self.get_logger().info(
            f'line_error started | receives line data on {SENSORS_TOPIC} | '
            f'publishes error on {ERROR_TOPIC}'
        )

    def param(self, name):
        """Returns the current value of a parameter (always up to date)"""
        # Reading the parameter every time is what makes changes take effect immediately
        return self.get_parameter(name).value

    def sensors_callback(self, msg: LineSensors):
        """Runs every time a new sensor reading arrives: computes and publishes the error"""
        out_msg = Error()
        out_msg.header = msg.header

        if not msg.line_detected:
            min_search_angle = self.param('min_search_angle')
            search_spin_angle = abs(self.param('search_spin_angle'))
            initial_search_angle = self.param('initial_search_angle')

            # Gira em torno do próprio eixo (error_linear = 0.0) na direção da última leitura
            if self.last_angle_error is not None:
                search_angle = self.last_angle_error
                if abs(search_angle) < min_search_angle:
                    search_angle = search_spin_angle if search_angle >= 0.0 else -search_spin_angle
            else:
                search_angle = initial_search_angle

            sin_err = math.sin(search_angle)
            cos_err = math.cos(search_angle)

            out_msg.error_linear = 0.0
            out_msg.error_angular_sen = float(sin_err)
            out_msg.error_angular_cos = float(cos_err)
            out_msg.error_angular = float(math.atan2(sin_err, cos_err))

            self.publisher_.publish(out_msg)

            self.get_logger().info(
                f'LINE LOST (line_detected=False) | SPIN IN PLACE error_linear=0.000 '
                f'last_angle={search_angle:+.2f} | '
                f'PUBLISHED {ERROR_TOPIC}: linear=0.000 sin={sin_err:+.3f} cos={cos_err:+.3f}',
                throttle_duration_sec=self.param('log_period'),
            )
            return

        # Linha detectada: atualiza o último erro angular conhecido e avança suavemente
        angle_error = float(msg.line_position) - self.param('line_reference')
        self.last_angle_error = angle_error

        follow_linear = self.param('follow_linear_error')
        sin_err = math.sin(angle_error)
        cos_err = math.cos(angle_error)

        out_msg.error_linear = follow_linear
        out_msg.error_angular_sen = float(sin_err)
        out_msg.error_angular_cos = float(cos_err)
        out_msg.error_angular = float(math.atan2(sin_err, cos_err))

        self.publisher_.publish(out_msg)

        self.get_logger().info(
            f'RECEIVED line_position={msg.line_position:+.2f} line_detected={msg.line_detected} | '
            f'angle_error = {angle_error:+.2f} | '
            f'PUBLISHED {ERROR_TOPIC}: linear={follow_linear:+.3f} '
            f'sin={sin_err:+.3f} cos={cos_err:+.3f}',
            throttle_duration_sec=self.param('log_period'),
        )


def main(args=None):
    rclpy.init(args=args)
    node = LineErrorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()