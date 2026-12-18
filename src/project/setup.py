from setuptools import find_packages, setup
import os
from glob import glob


package_name = 'project'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    # Tuple of files to be installed with the package
    # (destination, source_list)
    data_files=[
        # Registers the package in the ROS 2 package index (ament_index)
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        # Package manifest
        ('share/' + package_name, ['package.xml']),
        # Launch files
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        # Config files such as YAML and XML files
        (
            os.path.join('share', package_name, 'config'),
            glob('config/*.yaml') + glob('config/*.xml'),
        ),

    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='eduardo',
    maintainer_email='edusilvafarias@gmail.com',
    description='TODO: Package description',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            #follow object
            'follow_object_sensor = project.sensor.object_sensors:main',
            'follow_object_error = project.nav.object_error:main',

            #wall follower
            'wall_follower_error = project.nav.wall_error:main',

            #line follower
            'line_follower_sensor = project.sensor.line_sensors:main',
            'line_follower_error = project.nav.line_error:main',

            #circle trajectory
            'circle_trajectory = project.nav.circle_trajectory:main',
            #spiral trajectory
            'spiral_trajectory = project.nav.spiral_trajectory:main',
            #rectangle trajectory
            'rectangle_trajectory = project.nav.rectangle_trajectory:main',

            #Trajectory error
            'trajectory_error = project.nav.trajectory_error:main',

            #Control PID
            'linear_controller = project.control.pid_linear_controller:main',
            'angular_controller = project.control.pid_angular_controller:main',
            'cmd_velocity_mutex = project.control.cmd_velocity_mutex:main',
        ],
    },
)