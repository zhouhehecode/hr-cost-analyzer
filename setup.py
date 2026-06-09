from setuptools import setup, find_packages

setup(
    name="data-analyzer",
    version="0.1.0",
    packages=find_packages(),
    include_package_data=True,
    install_requires=[
        "click>=8.0",
        "pandas>=1.3",
        "numpy>=1.21",
        "matplotlib>=3.5",
        "seaborn>=0.11",
        "openpyxl>=3.0",
        "Jinja2>=3.0",
        "scipy>=1.7",
    ],
    entry_points={
        "console_scripts": [
            "data-analyzer=data_analyzer.cli:main",
        ],
    },
    python_requires=">=3.9",
)
