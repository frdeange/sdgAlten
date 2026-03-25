from setuptools import setup, find_packages

setup(
    name="excel",
    version="1.0.0",
    packages=find_packages(where="."),
    package_dir={"": "."},
    install_requires=["openpyxl>=3.1.0"],
)
