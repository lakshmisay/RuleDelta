import csv
import json

import pytest

from ruledelta import compare


def test_empty(tmp_path, capsys):
    p = tmp_path / "r"
    r = compare(data=[], old_rule=bool, new_rule=bool)
    r.show()
    assert "N/A" in capsys.readouterr().out
    data = json.loads(r.to_json(p))
    assert (
        data["summary"]["change_rate"] is None
        and data["schema_version"] == "1"
        and "changes" not in data
    )
    with pytest.raises(ValueError):
        r.to_csv(p)
    compare(data=[], old_rule=bool, new_rule=bool, include_details=True).to_csv(p)
    assert len(p.read_text().splitlines()) == 1


@pytest.mark.parametrize("prefix", [" =", "+", "-", "@", "\t", "\r", "\x01"])
def test_hostile(tmp_path, prefix):
    value = prefix + '<script>,"é'
    r = compare(
        data=[{"x": value}],
        id_key="x",
        group_by="x",
        old_rule=bool,
        new_rule=lambda _: False,
        include_details=True,
    )
    p = tmp_path / "out"
    r.to_html(p)
    assert "<script>" not in p.read_text(
        encoding="utf8"
    ) and "&lt;script&gt;" in p.read_text(encoding="utf8")
    r.to_csv(p)
    with p.open(encoding="utf8", newline="") as f:
        assert list(csv.reader(f))[1][:2] == ["'" + value] * 2
    assert json.loads(r.to_json())["changes"][0]["id"] == value
