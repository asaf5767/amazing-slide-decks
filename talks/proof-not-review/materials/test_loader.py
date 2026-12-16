from hypothesis import given, strategies as st
from loader import Table, load

@given(st.lists(st.integers(), min_size=1))
def test_a_retry_never_adds_rows(batch):
    table = Table()
    load(table, "2026-12-15", batch)
    once = list(table.rows)
    load(table, "2026-12-15", batch)    # the retry
    assert table.rows == once
