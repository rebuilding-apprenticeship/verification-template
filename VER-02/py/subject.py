"""What your tests import: `from subject import split_refund`.

Leave this file as it is. By default it gives you tally's own split_refund. The checks set
SPLIT_REFUND_IMPL to run your tests against other implementations.
"""

import importlib.util
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tally" / "py"))

_impl = os.environ.get("SPLIT_REFUND_IMPL")
if _impl:
    _spec = importlib.util.spec_from_file_location("split_refund_impl", _impl)
    _module = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_module)
    split_refund = _module.split_refund
else:
    from tally.money import split_refund  # noqa: F401
