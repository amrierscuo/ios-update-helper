"""Test package. All per-user state goes to a temporary directory, never to the real profile."""
import os
import tempfile

os.environ["IUH_DATA_DIR"] = tempfile.mkdtemp(prefix="iuh-tests-")
