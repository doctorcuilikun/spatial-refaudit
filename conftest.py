# Put the repository root on sys.path so that a plain "pytest" run works after a clone,
# before the package has been installed (CI installs it, readers may not).
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
