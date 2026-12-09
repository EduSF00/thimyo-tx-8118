from setuptools import find_packages, setup
import os
from glob import glob


package_name = 'project'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (
            os.path.join('share', package_name, 'config'),
            glob('config/*.yaml') + glob('config/demo_graphic_position.xml'),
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
            'follow_object_distance = project.sensor.object_distance:main',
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