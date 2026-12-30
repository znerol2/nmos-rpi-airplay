"""pytest setup: puts tests/tools on the import path so the suites can import rtpgen and rtpcap."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
