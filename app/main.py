import os
import sys

os.environ.pop('PYTHONHOME', None)  # set by the macOS launcher; the engines have their own Python

from studio.window import main

sys.exit(main())
