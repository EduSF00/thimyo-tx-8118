"""Recebe o erro linear (/error) e publica a velocidade linear (cmd_linear)."""

from statistics import median

import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64
from project_msgs.msg import Error

ERROR_TOPIC = '/error'
CMD_LINEAR_TOPIC = 'cmd_linear'
BUFFER_SIZE = 10     # amostras do filtro mediano
MSG_TIMEOUT = 1.0    # s sem mensagem de erro -> velocidade zero
DEFAULT_DT = 0.1     # mesmo período do distance_object


class LinearController(Node):

    def __init__(self):
        super().__init__('linear_controller')
        self.declare_parameter('kp_linear', 2.5)
        self.declare_parameter('ki_linear', 0.3)
        self.declare_parameter('kd_linear', 0.2)
        self.declare_parameter('linear_value_min', -1.0)
        self.declare_parameter('linear_value_max', 1.0)
        self.declare_parameter('dead_zone_linear', 0.02)
        self.declare_parameter('max_linear_velocity', 0.14)

        self.reset_pid()

        self.cmd_pub = self.create_publisher(Float64, CMD_LINEAR_TOPIC, 10)
        self.error_sub = self.create_subscription(
            Error, ERROR_TOPIC, self.error_callback, 10)

        # Zera a velocidade quando fica sem referência
        self.last_rx_time = self.get_clock().now()
        self.watchdog_timer = self.create_timer(0.1, self.watchdog_callback)

    def param(self, name):
        return float(self.get_parameter(name).value)

    def reset_pid(self):
        self.integral = 0.0
        self.error_buffer = []
        self.previous_filtered = None
        self.previous_error = 0.0
        self.last_message_time = None

    def publish_velocity(self, value):
        self.cmd_pub.publish(Float64(data=float(value)))

    def watchdog_callback(self):
        elapsed = (self.get_clock().now() - self.last_rx_time).nanoseconds / 1e9
        if elapsed > MSG_TIMEOUT:
            self.reset_pid()
            self.publish_velocity(0.0)

    def error_callback(self, msg: Error):
        self.last_rx_time = self.get_clock().now()

        # seno e cosseno zerados = objeto não detectado
        if msg.error_angular_sen == 0.0 and msg.error_angular_cos == 0.0:
            self.reset_pid()
            self.publish_velocity(0.0)
            return

        now = self.get_clock().now()
        if self.last_message_time is None:
            dt = DEFAULT_DT
        else:
            dt = (now - self.last_message_time).nanoseconds / 1e9
        self.last_message_time = now

        # error_linear = -1.0 indica perda de alvo/linha
        if float(msg.error_linear) == -1.0:
            self.integral = 0.0
            self.previous_error = -1.0
            self.publish_velocity(0.0)
            return

        error = float(msg.error_linear)
        if abs(error) < self.param('dead_zone_linear'):
            error = 0.0

        # zera a integral na zona morta ou quando o erro troca de sinal
        if error == 0.0 or self.previous_error * error < 0.0:
            self.integral = 0.0
        self.previous_error = error

        limit = self.param('max_linear_velocity')
        self.publish_velocity(max(-limit, min(self.pid_step(error, dt), limit)))

    def median_filter(self, sample):
        """Adiciona a amostra à janela e retorna a mediana."""
        self.error_buffer.append(sample)
        if len(self.error_buffer) > BUFFER_SIZE:
            self.error_buffer.pop(0)
        return median(self.error_buffer)

    def pid_step(self, error, dt):
        # P
        p = self.param('kp_linear') * error

        # I (acumulador saturado, anti-windup)
        self.integral = max(
            self.param('linear_value_min'),
            min(self.integral + error * dt, self.param('linear_value_max')))
        i = self.param('ki_linear') * self.integral

        # D (sobre o erro filtrado)
        filtered = self.median_filter(error)
        if self.previous_filtered is None or dt <= 0:
            derivative = 0.0
        else:
            derivative = (filtered - self.previous_filtered) / dt
        self.previous_filtered = filtered
        d = self.param('kd_linear') * derivative

        return p + i + d


def main(args=None):
    rclpy.init(args=args)
    node = LinearController()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
