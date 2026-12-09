import math
import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import ParameterDescriptor, FloatingPointRange
from project_msgs.msg import LocalizationObject, Error

POSITION_TOPIC = '/object_position'
ERROR_TOPIC = '/error'
MAX_DISTANCE_ERROR = 0.05     # m
MAX_ANGULAR_ERROR = 1.0       # rad

# Parameter table: (default_value, description, min_value, max_value)
# Non-float parameters use None for range limits
PARAM_INFO = {
    'wall_side':     ('right', 'Side of the wall to follow ("right" or "left")', None, None),
    'wall_distance': (0.14,    'Desired wall distance in meters (laser/sensor reference)', 0.01, 2.0),
    'wall_angle':    (0.70,    'Target viewing angle to the wall in radians', -3.1416, 3.1416),
    'distance_gain': (6.0,     'Weight applied to the distance error (rad/m)', 0.0, 50.0),
    'forward_error': (0.04,    'Base linear error command (v = kp_linear * forward_error)', 0.0, 1.0),
    'search_turn':   (0.20,    'Angular error magnitude used when searching for a lost wall', 0.0, 3.1416),
}


def clamp(value, limit):
    # Clamps a numeric value symmetrically to [-limit, +limit]."""
    return max(-limit, min(value, limit))


def compute_angular_error(distance, bearing, side, wall_distance,
                          wall_angle, distance_gain):
    
    #Computes the clamped angular error for wall following.

    #side: -1.0 = wall on the right, +1.0 = wall on the left.
    #Positive result = turn left.

    distance_error = clamp(distance - wall_distance, MAX_DISTANCE_ERROR)
    angle_error = bearing - side * wall_angle
    total = side * distance_gain * distance_error + angle_error
    return clamp(total, MAX_ANGULAR_ERROR)


class WallError(Node):

    def __init__(self):
        super().__init__('wall_error')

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

        # Tracks whether a wall has been detected at least once
        self.wall_found = False

        # ROS 2 Publisher and Subscriber
        self.publisher_ = self.create_publisher(Error, ERROR_TOPIC, 10)
        self.position_sub = self.create_subscription(
            LocalizationObject, POSITION_TOPIC, self.position_callback, 10
        )

    def param(self, name):
        # Returns the current value of the specified ROS 2 parameter.
        return self.get_parameter(name).value

    def position_callback(self, msg: LocalizationObject):
        # Computes and publishes linear and angular tracking errors from wall detection.
        side = 1.0 if self.param('wall_side') == 'left' else -1.0

        if msg.distance_linear >= 0.0:
            # Valid wall reading available
            self.wall_found = True
            angular_error = compute_angular_error(
                msg.distance_linear,
                msg.distance_angular,
                side,
                self.param('wall_distance'),
                self.param('wall_angle'),
                self.param('distance_gain'),
            )
        elif self.wall_found:
            # Wall lost (e.g., outer corner): turn toward the wall side to reacquire it
            angular_error = side * self.param('search_turn')
        else:
            # No wall detected yet: drive straight ahead
            angular_error = 0.0

        out = Error()
        out.header.stamp = self.get_clock().now().to_msg()
        out.header.frame_id = msg.header.frame_id

        # Scale down linear error smoothly during sharper turns while keeping a minimum floor
        factor = 1.0 - abs(angular_error) / MAX_ANGULAR_ERROR
        out.error_linear = max(0.025, float(self.param('forward_error')) * factor)
        out.error_angular_sen = math.sin(angular_error)
        out.error_angular_cos = math.cos(angular_error)

        self.publisher_.publish(out)


def main(args=None):
    rclpy.init(args=args)
    node = WallError()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()