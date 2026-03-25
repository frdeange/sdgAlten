from setuptools import setup, find_packages

setup(
    name="onelake",
    version="1.0.0",
    packages=find_packages(where="."),
    package_dir={"": "."},
    install_requires=[
        "azure-storage-file-datalake>=12.14.0",
        "azure-identity>=1.15.0",
    ],
)
