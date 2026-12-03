import math
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from project_msgs.msg import Error
from statistics import median

"""Recive
error linear
error angular sen
error angular cos 
"""
ERROR_TOPIC = '/error'
CMD_VEL_TOPIC = 'cmd_vel'
BUFFER_SIZE = 10
MSG_TIMEOUT = 1.0   # s sem mensagem de erro -> para o robô

class Buffer():
    def __init__(self):
        self.buffer_values = []
        self.previous_filtered = None

    def update(self, value):
        self.buffer_values.append(value)
        if len(self.buffer_values) > BUFFER_SIZE:
            self.buffer_values.pop(0)

class ControlPID(Node):

    def __init__(self):
        super().__init__('ControlPID')
        self.declare_parameter("kp_linear", 2.5)
        self.declare_parameter("ki_linear", 0.3)
        self.declare_parameter("kd_linear", 0.2)

        self.declare_parameter("kp_angular", 2.5)
        self.declare_parameter("ki_angular", 0.05)
        self.declare_parameter("kd_angular", 0.05)
        
        self.declare_parameter("linear_value_min", -1.0)
        self.declare_parameter("linear_value_max", 1.0)
        self.declare_parameter("angular_value_min", -0.5)
        self.declare_parameter("angular_value_max", 0.5)

        self.declare_parameter("dead_zone_linear", 0.02)
        self.declare_parameter("dead_zone_angular", 0.1)

        self.declare_parameter("max_linear_velocity", 0.14)
        self.declare_parameter("max_angular_velocity", 1.5)


        self.reset_pid()   # cria integrais, buffers e last_message_time = None

        self.cmd_pub = self.create_publisher(Twist, CMD_VEL_TOPIC, 10)
        self.error_sub = self.create_subscription(Error, ERROR_TOPIC, self.error_callback, 10)

        #para o carinho quando fica sem referencia
        self.last_rx_time = self.get_clock().now()
        self.watchdog_timer = self.create_timer(0.1, self.watchdog_callback)


    def reset_pid(self):
        self.previous_linear_integral = 0.0
        self.previous_angular_integral = 0.0
        self.linear_buffer = Buffer()
        self.angular_buffer = Buffer()
        self.last_message_time = None

    def watchdog_callback(self):
        elapsed = (self.get_clock().now() - self.last_rx_time).nanoseconds / 1e9
        if elapsed > MSG_TIMEOUT:
            self.reset_pid()
            self.cmd_pub.publish(Twist())   # velocidades zero

    def error_callback(self, msg: Error):
        self.last_rx_time = self.get_clock().now()

        cmd = Twist()

        # seno e cosseno zerados = objeto não detectado
        if msg.error_angular_sen == 0.0 and msg.error_angular_cos == 0.0:
            self.reset_pid()
            self.cmd_pub.publish(cmd)
            return

        now = self.get_clock().now()
        if self.last_message_time is None:
            dt = 0.1                     # mesmo período do distance_object
        else:
            dt = (now - self.last_message_time).nanoseconds / 1e9
        self.last_message_time = now

        # Trata perda de alvo/linha (-1.0) antes de aplicar a zona morta
        if float(msg.error_linear) == -1.0:
            self.previous_linear_integral = 0.0
            self.previous_angular_integral = 0.0
            self.prev_linear_error = -1.0
            self.cmd_pub.publish(cmd)
            return

        angular_error = self.angle_from_sin_cos(msg.error_angular_sen, msg.error_angular_cos)

        linear_error = self.apply_dead_zone(msg.error_linear, float(self.get_parameter('dead_zone_linear').value))
        angular_error = self.apply_dead_zone(angular_error, float(self.get_parameter('dead_zone_angular').value))

        prev_linear_error = getattr(self, "prev_linear_error", 0.0)
        if linear_error == 0.0 or (prev_linear_error * linear_error < 0.0):
            self.previous_linear_integral = 0.0
        self.prev_linear_error = linear_error

        if angular_error == 0.0:
            self.previous_angular_integral = 0.0

        v, w = self.velocity_controller(linear_error, angular_error, dt)

        cmd.linear.x = max(-float(self.get_parameter('max_linear_velocity').value), min(v, float(self.get_parameter('max_linear_velocity').value)))
        cmd.angular.z = max(-float(self.get_parameter('max_angular_velocity').value), min(w, float(self.get_parameter('max_angular_velocity').value)))
        
        self.cmd_pub.publish(cmd)

    def proportional_term(self, error, kp):
        return kp * error

    
    def integral_term(self, integral, ki):
        return ki * integral
    
    #Funções auxiliares da Integral

    #Saturar a integral e normalizar
    def saturated_integral(self, error, integral, dt, i_min, i_max):
        """Integra o erro e satura o acumulador (anti-windup)."""
        value = integral + error * dt
        return max(i_min, min(value, i_max))


    def derivative_term(self, d_value, kd):
        return kd * d_value

    #Calcular median filter - para não aumentar o ruido
    def median_filter(self, sample, buffer: Buffer):
        """Adiciona a amostra à janela e retorna a mediana."""
        buffer.update(sample)
        return median(buffer.buffer_values)

    def derivative(self, value, previous, dt):
        """Derivada numérica. Retorna 0 na primeira amostra."""
        if previous is None or dt <= 0:
            return 0.0
        return (value - previous) / dt

    def apply_dead_zone(self, error, limit):
        """Retorna 0 se o erro estiver dentro da zona morta."""
        return 0.0 if abs(error) < limit else error


    #Trabalhando com angulo 
    def angle_from_sin_cos(self, sin_error, cos_error):
        """Calcula o erro angular, em radianos, a partir do seno e do cosseno."""
        return math.atan2(sin_error, cos_error)

    #Normaliza o angulo em +pi e -pi
    def normalize_angle(self, angle):
        """Normaliza um ângulo para o intervalo [-pi, pi]."""
        return math.atan2(math.sin(angle), math.cos(angle))

    #
    def track_continuous_angle(self, angle, previous):
        """
        Torna o ângulo contínuo, evitando saltos de 2*pi na passagem por +/-pi.
        """
        if previous is None:
            return angle   # Inicializa a série na primeira leitura.
        return previous + self.normalize_angle(angle - previous) # Soma apenas o deslocamento real.


    def pid_step(self, error, previous_integral, value_min, value_max, dt,
             kp, ki, kd, buffer):

        #-kp*error
        proportional_value = self.proportional_term(error, kp)

        #satura a integral entre um valor mínimo e máximo (integral definida)
        integral = self.saturated_integral(error, previous_integral, dt, value_min, value_max)


        #-ki*error
        integral_value = self.integral_term(integral, ki)

        #Filtra os valores
        filtered = self.median_filter(error, buffer)

        derivada = self.derivative(filtered, buffer.previous_filtered, dt)
        #atualiza o valor anterior
        buffer.previous_filtered = filtered

        #-kd*error
        derivative_value = self.derivative_term(derivada, kd)

        return proportional_value + integral_value + derivative_value, integral


    def velocity_controller(self, linear_error, angular_error, dt):

        linear_value_max = float(self.get_parameter('linear_value_max').value)
        linear_value_min = float(self.get_parameter('linear_value_min').value)
        angular_value_max = float(self.get_parameter('angular_value_max').value)
        angular_value_min = float(self.get_parameter('angular_value_min').value)

        kp_linear = float(self.get_parameter('kp_linear').value)
        ki_linear = float(self.get_parameter('ki_linear').value)
        kd_linear = float(self.get_parameter('kd_linear').value)

        kp_angular = float(self.get_parameter('kp_angular').value)
        ki_angular = float(self.get_parameter('ki_angular').value)
        kd_angular = float(self.get_parameter('kd_angular').value)


        v, self.previous_linear_integral = self.pid_step(
            linear_error, self.previous_linear_integral,
            linear_value_min, linear_value_max, dt,
            kp_linear, ki_linear, kd_linear, self.linear_buffer)

        w, self.previous_angular_integral = self.pid_step(
            angular_error, self.previous_angular_integral,
            angular_value_min, angular_value_max, dt,
            kp_angular, ki_angular, kd_angular, self.angular_buffer)

        return v, w

def main(args=None):
    rclpy.init(args=args)
    node = ControlPID()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()



