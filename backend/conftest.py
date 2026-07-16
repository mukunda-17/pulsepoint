"""
conftest.py — pytest configuration for the VERDICT test suite.

Adds the backend/ directory to sys.path so that `import nexus` resolves
without an explicit package install during CI.
"""
import sys
import os

# Insert the backend directory so pytest can find the `nexus` package.
sys.path.insert(0, os.path.dirname(__file__))
