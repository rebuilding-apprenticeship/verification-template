"""Hypothesis settings for VER-05. Leave this file as it is.

Runs are derandomised (the same examples every run), so a property that fails, fails every time,
and the checks are reproducible. Change max_examples per test with @settings if you need to.
"""

from hypothesis import HealthCheck, settings

settings.register_profile("ver05", derandomize=True, max_examples=300, database=None, deadline=None,
                          suppress_health_check=[HealthCheck.too_slow])
settings.load_profile("ver05")
