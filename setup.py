from setuptools import setup

setup(
    name='csv-worker',
    version='0.1.0',
    py_modules=['csv_worker'],
    install_requires=['requests', 'python-dotenv'],
    entry_points={
        'console_scripts': [
            'csv-worker=csv_worker:main',
        ],
    },
)