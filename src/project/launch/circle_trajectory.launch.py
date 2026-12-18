import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    device_arg = DeclareLaunchArgument(
        'device',
        default_value='ser:name=Thymio',
        description='Dispositive name or serial port (e.g., ser:name=Thymio)',
    )
    simulation_arg = DeclareLaunchArgument(
        'simulation',
        default_value='False',
        description='Mode simulation (True/False)',
    )
    emit_ground_raw_arg = DeclareLaunchArgument(
        'emit_ground_raw',
        default_value='1',
        description='Emits raw data from the floor sensor',
    )

    thymio_driver_share = get_package_share_directory('thymio_driver')
    # Ajuste o nome do arquivo se no thymio_driver for main.launch.py em vez de main.launch
    thymio_driver_launch_path = os.path.join(
        thymio_driver_share, 'launch', 'main.launch'
    )

    thymio_driver_launch = IncludeLaunchDescription(
        AnyLaunchDescriptionSource(thymio_driver_launch_path),
        launch_arguments={
            'device': LaunchConfiguration('device'),
            'simulation': LaunchConfiguration('simulation'),
            'emit_ground_raw': LaunchConfiguration('emit_ground_raw'),
        }.items(),
    )

    circle_trajectory = Node(
        package='project',
        executable='circle_trajectory',
        name='circle_trajectory',
        output='screen',
    )
    trajectory_error = Node(
        package='project',
        executable='trajectory_error',
        name='trajectory_error',
        output='screen',
    )

    linear_controller = Node(
        package='project',
        executable='linear_controller',
        name='pid_linear_controller',
        output='screen',
    )
    angular_controller = Node(
        package='project',
        executable='angular_controller',
        name='pid_angular_controller',
        output='screen',
    )
    cmd_velocity_mutex = Node(
        package='project',
        executable='cmd_velocity_mutex',
        name='cmd_velocity_mutex',
        output='screen',
    )

    layout_path = os.path.join(
        get_package_share_directory('project'),
        'config',
        'demo_graphic_position.xml',
    )

    plotjuggler = ExecuteProcess(
        cmd=['ros2', 'run', 'plotjuggler', 'plotjuggler', '-l', layout_path],
        output='screen',
    )

    return LaunchDescription([
        device_arg,
        simulation_arg,
        emit_ground_raw_arg,
        thymio_driver_launch,
        circle_trajectory,
        trajectory_error,
        linear_controller,
        angular_controller,
        cmd_velocity_mutex,
        plotjuggler,
    ])