"""What your property tests import:

    from subject import split_refund, paginate_statement, normalize_display_name, CURRENCIES

Leave this file as it is. `python run.py run VER-05` and the checks set VER05_IMPL to the build your
tests run against (the build under test, or the checks' own builds).
"""

import importlib.util
import os

_impl = os.environ.get("VER05_IMPL")
if not _impl:
    raise RuntimeError("No build to test. Run your properties with: python run.py run VER-05")
_spec = importlib.util.spec_from_file_location("ver05_build", _impl)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)

split_refund = _module.split_refund
paginate_statement = _module.paginate_statement
normalize_display_name = _module.normalize_display_name
CURRENCIES = {"USD": 2, "EUR": 2, "GBP": 2, "JPY": 0, "KWD": 3}
