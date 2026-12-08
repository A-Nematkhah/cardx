from Cython.Build import cythonize
from setuptools import Extension, setup

sources = ["src/" + name for name in (
    "rvo2.pyx", "Agent.cpp", "KdTree.cpp", "Obstacle.cpp", "RVOSimulator.cpp",
)]
setup(
    name="pyrvo2",
    version="0.0.0",
    ext_modules=cythonize([Extension("rvo2", sources, include_dirs=["src"], language="c++")]),
)
