import math
import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import ParameterDescriptor, FloatingPointRange
from sensor_msgs.msg import LaserScan
from project_msgs.msg import LocalizationObject

SCAN_TOPIC = '/proximity/laser'
TIMER_PERIOD = 0.1  # seconds

# Parameter table: (default_value, description, min_value, max_value)
PARAM_INFO = {
    'saturation_intensity': (
        4600.0,
        'Intensity threshold above which the sensor is considered saturated',
        0.0,
        5000.0,
    ),
    'detection_threshold': (
        500.0,
        'Minimum peak intensity required to consider an object detected',
        0.0,
        5000.0,
    ),
}


class ObjectSensor:
    # Computes intensity-weighted object distance and bearing from a LaserScan.

    def __init__(self):
        self.object_distance = None
        self.object_angle = None

    def update(
        self,
        scan: LaserScan,
        saturation_intensity: float,
        detection_threshold: float,
    ):
        # Updates estimated object polar coordinates from the latest laser scan.
        weighted_x_sum = 0.0
        weighted_y_sum = 0.0
        total_intensity = 0.0
        max_intensity = 0.0

        for index, (distance, intensity) in enumerate(zip(scan.ranges, scan.intensities)):
            sensor_angle = scan.angle_min + index * scan.angle_increment

            # Ignore empty readings and rear-facing beams (cos(angle) <= 0)
            if intensity == 0 or math.cos(sensor_angle) <= 0:
                continue

            max_intensity = max(max_intensity, intensity)

            # Use minimum range when saturated to avoid unreliable long-range readings
            if intensity >= saturation_intensity:
                distance = scan.range_min

            # Accumulate intensity-weighted Cartesian coordinates
            weighted_x_sum += intensity * distance * math.cos(sensor_angle)
            weighted_y_sum += intensity * distance * math.sin(sensor_angle)
            total_intensity += intensity

        # Clear detection if no valid intensity or peak falls below threshold
        if total_intensity == 0 or max_intensity < detection_threshold:
            self.object_distance = None
            self.object_angle = None
        else:
            object_x = weighted_x_sum / total_intensity
            object_y = weighted_y_sum / total_intensity
            self.object_distance = math.hypot(object_x, object_y)
            self.object_angle = math.atan2(object_y, object_x)


class ObjectLocalization(Node):
    # ROS 2 node that publishes detected object localization data.

    def __init__(self):
        super().__init__('object_localization')

        # Declare all parameters with descriptions and floating-point limits using PARAM_INFO
        for name, (default, description, low, high) in PARAM_INFO.items():
            descriptor = ParameterDescriptor(
                description=description,
                floating_point_range=[
                    FloatingPointRange(from_value=low, to_value=high, step=0.0)
                ],
            )
            self.declare_parameter(name, default, descriptor)

        # ROS 2 Publisher, Subscriber, and Timer
        self.publisher_ = self.create_publisher(LocalizationObject, 'object_position', 10)
        self.scan_sub = self.create_subscription(
            LaserScan, SCAN_TOPIC, self.scan_callback, 10
        )
        self.timer = self.create_timer(TIMER_PERIOD, self.timer_callback)

        self.sensor = ObjectSensor()

    def scan_callback(self, msg: LaserScan):
        # Passes current parameter values and new scan data to the sensor processor.
        sat_intensity = self.get_parameter('saturation_intensity').value
        threshold = self.get_parameter('detection_threshold').value
        self.sensor.update(msg, sat_intensity, threshold)

    def timer_callback(self):
        # Publishes the latest object localization message at a fixed rate.
        msg = LocalizationObject()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'base_link'

        if self.sensor.object_distance is None or self.sensor.object_angle is None:
            # Sentinel values indicating no valid object detection
            msg.distance_linear = -1.0
            msg.distance_angular = 0.0
            msg.sen_angular = 0.0
            msg.cos_angular = 0.0
        else:
            angle = float(self.sensor.object_angle)
            msg.distance_linear = float(self.sensor.object_distance)
            msg.distance_angular = angle
            msg.sen_angular = math.sin(angle)
            msg.cos_angular = math.cos(angle)

        self.publisher_.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = ObjectLocalization()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()