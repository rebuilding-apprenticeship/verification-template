"""Properties of paginate_statement. See VER-05/contracts.md for what it promises.

Each property is a test decorated with @given. Write at least two.
"""

from hypothesis import given
from hypothesis import strategies as st

from subject import CURRENCIES, paginate_statement  # noqa: F401
