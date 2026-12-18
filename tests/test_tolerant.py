import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from rules import split_by_place  # noqa: E402


def test_split_by_place_any_phrasing():
    assert split_by_place("LaneSure reimburses towing up to ₹3,000 per claim when the loss happens within a Metro "
                          "City, and up to ₹1,500 per claim when it happens anywhere else.") == (3000, 1500)
    assert split_by_place("Towing charges are reimbursed to a maximum of ₹3,000 per claim for a loss inside a Metro "
                          "City, and to a maximum of ₹1,500 per claim for a loss elsewhere.") == (3000, 1500)
    assert split_by_place("In a Metro City towing is paid up to ₹4,000; outside the Metro Cities up to ₹2,000.") \
        == (4000, 2000)


def test_split_by_place_one_figure_reads_nothing():
    assert split_by_place("Towing is paid up to ₹3,000 per claim.") == (None, None)
