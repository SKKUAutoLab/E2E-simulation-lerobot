from setuptools import find_packages, setup

package_name = 'e2e_pkg'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='hhk-laptop',
    maintainer_email='whaihong@g.skku.edu',
    description='TODO: Package description',
    license='TODO: License declaration',
    # tests_require=['pytest'],
    extras_require={
        'test': ['pytest'],
    },
    entry_points={
        'console_scripts': [
            'resnet18_node = e2e_pkg.resnet18_node:main',
            'smolvla_node = e2e_pkg.smolvla_node:main',
            # 'lightemma_node = e2e_pkg.lightemma_node:main',
            # 'safeauto_node = e2e_pkg.safeauto_node:main',
            # 'safeauto_server_node = e2e_pkg.safeauto_server_node:main',
            # 'safeauto_client_node = e2e_pkg.safeauto_client_node:main',
            # 'e2e_motion_node = e2e_pkg.e2e_motion_node:main',
        ],
    },
)
