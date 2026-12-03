"""
Seguidor de parede.

distance_object --(object_position)--> wall_error --(error)--> control_pid

Substitui o object_error: não rode os dois ao mesmo tempo.
"""
import math

import rclpy
from rclpy.node import Node
from project_msgs.msg import LocalizationObject, Error

POSITION_TOPIC = '/object_position'
ERROR_TOPIC = '/error'

PARAMS = {
    'wall_side': 'right',     # lado da parede: 'right' ou 'left'
    'wall_distance': 0.14,    # m, distância desejada (referência do laser)
    'wall_angle': 0.70,       # rad, direção em que a parede deve ser vista
    'distance_gain': 6.0,     # rad/m, peso do erro de distância
    'forward_error': 0.04,    # erro linear fixo: v = kp_linear * forward_error
    'search_turn': 0.20,      # erro angular usado ao perder a parede
}

MAX_DISTANCE_ERROR = 0.05     # m
MAX_ANGULAR_ERROR = 1.0       # rad


def clamp(value, limit):
    return max(-limit, min(value, limit))


def compute_angular_error(distance, bearing, side, wall_distance,
                          wall_angle, distance_gain):
    """
    side: -1 = parede à direita, +1 = parede à esquerda.
    Resultado positivo = virar para a esquerda.
    """
    distance_error = clamp(distance - wall_distance, MAX_DISTANCE_ERROR)
    angle_error = bearing - side * wall_angle
    total = side * distance_gain * distance_error + angle_error
    return clamp(total, MAX_ANGULAR_ERROR)


class WallError(Node):

    def __init__(self):
        super().__init__('wall_error')
        for name, default in PARAMS.items():
            self.declare_parameter(name, default)

        self.wall_found = False
        self.publisher_ = self.create_publisher(Error, ERROR_TOPIC, 10)
        self.position_sub = self.create_subscription(
            LocalizationObject, POSITION_TOPIC, self.position_callback, 10)

    def param(self, name):
        return self.get_parameter(name).value

    def position_callback(self, msg: LocalizationObject):
        side = 1.0 if self.param('wall_side') == 'left' else -1.0

        if msg.distance_linear >= 0.0:
            self.wall_found = True
            angular_error = compute_angular_error(
                msg.distance_linear, msg.distance_angular, side,
                self.param('wall_distance'), self.param('wall_angle'),
                self.param('distance_gain'))
        elif self.wall_found:
            # Perdeu a parede (quina externa): curva para o lado dela
            angular_error = side * self.param('search_turn')
        else:
            # Ainda não achou nenhuma parede: segue em frente
            angular_error = 0.0

        out = Error()
        out.header.stamp = self.get_clock().now().to_msg()
        out.header.frame_id = msg.header.frame_id
        #out.error_linear = float(self.param('forward_error'))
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