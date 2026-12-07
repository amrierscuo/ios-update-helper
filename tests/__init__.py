"""Test package. All per-user state goes to a temporary directory, never to the real profile."""
import atexit
import os
import shutil
import tempfile

_DATA = tempfile.mkdtemp(prefix="iuh-tests-")
os.environ["IUH_DATA_DIR"] = _DATA
atexit.register(shutil.rmtree, _DATA, ignore_errors=True)
