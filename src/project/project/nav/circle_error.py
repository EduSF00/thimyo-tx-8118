import math
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Pose2D
from std_msgs.msg import Float64MultiArray
from project_msgs.msg import Error

POSE_TOPIC = '/robot_pose2d'
TARGET_TOPIC = '/target_point'
CIRCLE_STATE_TOPIC = '/circle_state'
ERROR_TOPIC = '/error'
LOG_PERIOD = 0.5


class ErrorNode(Node):
    def __init__(self):
        super().__init__('error_node')
        self.current_pose = None
        self.target_point = None

        # Estado publicado por TrajectoryNode em /circle_state: [phi, laps, v, k, sense]
        self.circle_phi = None
        self.circle_laps = 0.0
        self.circle_v = 0.0
        self.circle_k = 1.0
        self.circle_sense = 1.0

        self.sub_pose = self.create_subscription(Pose2D, POSE_TOPIC, self.pose_callback, 10)
        self.sub_target = self.create_subscription(Pose2D, TARGET_TOPIC, self.target_callback, 10)
        self.sub_state = self.create_subscription(
            Float64MultiArray, CIRCLE_STATE_TOPIC, self.circle_state_callback, 10
        )
        self.pub_error = self.create_publisher(Error, ERROR_TOPIC, 10)

        self.get_logger().info(
            f'circle_error started | receives pose on {POSE_TOPIC}, target on {TARGET_TOPIC} '
            f'and state on {CIRCLE_STATE_TOPIC} | publishes error on {ERROR_TOPIC}'
        )

    def pose_callback(self, msg: Pose2D):
        self.current_pose = msg
        self._compute_and_publish()

    def target_callback(self, msg: Pose2D):
        self.target_point = msg
        self._compute_and_publish()

    def circle_state_callback(self, msg: Float64MultiArray):
        if len(msg.data) >= 5:
            self.circle_phi = float(msg.data[0])
            self.circle_laps = float(msg.data[1])
            self.circle_v = float(msg.data[2])
            self.circle_k = float(msg.data[3])
            self.circle_sense = 1.0 if float(msg.data[4]) >= 0.0 else -1.0
            self._compute_and_publish()

    def _compute_and_publish(self):
        if self.current_pose is None or self.target_point is None:
            return

        ex = self.target_point.x - self.current_pose.x
        ey = self.target_point.y - self.current_pose.y
        error_linear = math.hypot(ex, ey)

        bearing_to_target = math.atan2(ey, ex)
        raw_angle_diff = bearing_to_target - self.current_pose.theta
        wrapped_angle_diff = math.atan2(math.sin(raw_angle_diff), math.cos(raw_angle_diff))

        # Pondera o erro angular com o ganho k publicado pela trajetória circular
        weighted_angle_error = self.circle_k * wrapped_angle_diff

        cos_err = math.cos(weighted_angle_error)
        sin_err = math.sin(weighted_angle_error)

        err_msg = Error()
        err_msg.header.stamp = self.get_clock().now().to_msg()
        err_msg.error_linear = float(error_linear)
        err_msg.error_angular_sen = float(sin_err)
        err_msg.error_angular_cos = float(cos_err)
        err_msg.error_angular = float(math.atan2(sin_err, cos_err))
        self.pub_error.publish(err_msg)

        phi_str = f'{self.circle_phi:+.2f}' if self.circle_phi is not None else 'None'
        self.get_logger().info(
            f'RECEIVED pose=({self.current_pose.x:+.2f}, {self.current_pose.y:+.2f}, yaw={self.current_pose.theta:+.2f}) '
            f'target=({self.target_point.x:+.2f}, {self.target_point.y:+.2f}) '
            f'state=(phi={phi_str}, laps={int(self.circle_laps)}, k={self.circle_k:.2f}, sense={self.circle_sense:+.0f}) | '
            f'angle_err={weighted_angle_error:+.2f} | '
            f'PUBLISHED {ERROR_TOPIC}: linear={error_linear:+.3f} sin={sin_err:+.3f} cos={cos_err:+.3f}',
            throttle_duration_sec=LOG_PERIOD,
        )


def main(args=None):
    rclpy.init(args=args)
    node = ErrorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()