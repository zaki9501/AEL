"""
AEAL Plugin Setup
"""
from setuptools import setup, find_packages

setup(
    name="aeal",
    version="0.1.0",
    description="Agent Execution & Accountability Layer - OpenClaw Plugin",
    author="Agent Ethos Team",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "web3>=6.15.0",
        "eth-account>=0.11.0",
        "eth-abi>=5.0.0",
        "pycryptodome>=3.20.0",
        "click>=8.1.0",
        "rich>=13.7.0",
        "orjson>=3.9.0",
        "aiofiles>=23.2.0",
    ],
    entry_points={
        "console_scripts": [
            "aeal=aeal.cli:main",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
)

