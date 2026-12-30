"""Runs cibuildwheel without needing an administrator.

For iOS, cibuildwheel wants python.org's Python installed on the Mac, and installing that takes administrator rights.
There it only runs the build tools and never ends up in a wheel, so the Python running this module does the job.
"""

import sys
from pathlib import Path
from unittest.mock import patch

from cibuildwheel.__main__ import main
from cibuildwheel.platforms import ios

if __name__ == "__main__":
    this_python = Path(sys.executable)
    with patch.object(ios, "install_build_cpython", return_value=this_python):
        main()
