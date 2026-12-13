"""Entry script used by Claude Code hooks and the status line.

It works from any working directory (hooks run in the project folder), so it
puts its own folder on sys.path before importing the package.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from deskbuddy.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
