"""The test process's setup: lumen's (``lumen.testing.pytest_configure``), so it leaves the GPU to the notebooks'
kernels (tests/test_notebooks.py)."""

from lumen.testing import pytest_configure  # noqa: F401 -- a pytest hook, found by its name here
