import zipfile
from pathlib import Path

import pytest

from marketlens.ingestion.fsds import parse_quarter, quarters_between, summarize_quarter


def test_quarters_between_crosses_year_boundary():
    assert quarters_between("2025q3", "2026q2") == ["2025q3", "2025q4", "2026q1", "2026q2"]


def test_bad_quarter_is_rejected():
    with pytest.raises(ValueError):
        parse_quarter("2025-Q3")


def test_summarize_counts_only_our_companies(tmp_path: Path):
    sub = "adsh\tcik\tname\n0001-26-1\t320193\tApple\n0002-26-1\t999\tOther Corp\n"
    num = "adsh\ttag\tvalue\n0001-26-1\tRevenues\t10\n0001-26-1\tNetIncomeLoss\t2\n0002-26-1\tRevenues\t5\n"
    path = tmp_path / "2026q3.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("sub.txt", sub)
        zf.writestr("num.txt", num)
    s = summarize_quarter(path, {"0000320193"})
    assert (s["sub_rows"], s["sub_rows_ours"], s["num_rows"], s["num_rows_ours"]) == (2, 1, 3, 2)
