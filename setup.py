from setuptools import setup

setup(
    name='insighta-cli',
    version='1.0.0',
    py_modules=['cli'],
    install_requires=[
        'click>=8.0.0',
        'requests>=2.31.0',
    ],
    entry_points={
        'console_scripts': [
            'insighta=cli:cli',
        ],
    },
    author='Nonzillions',
    description='Insighta Labs+ CLI Tool',
)