"""Tests for tally.money.split_refund. Run them with: python run.py run VER-02

Every test says, in a comment starting `# would catch:`, which wrong implementation it would
catch, for example:

    # would catch: an implementation that drops the remainder, so the parts sum to less than amount
    def test_parts_sum_to_amount():
        ...

Import the function through subject (leave subject.py alone):
"""

from subject import split_refund  # noqa: F401
