import json

from qualifier.data import load_companies


def test_load_companies(tmp_path):
    rows = [
        {"website": "a.ro", "operational_name": "A", "address": "{'country_code': 'ro'}", "primary_naics": "{'code': '488510'}", "employee_count": None},
        {"website": "a.ro", "operational_name": "A", "address": "{'country_code': 'ro'}", "primary_naics": "{'code': '488510'}", "employee_count": None},
        {"website": "a.com", "operational_name": "A", "address": "{'country_code': 'ro'}", "primary_naics": "not a dict", "employee_count": 5},
        {"website": None, "operational_name": "C", "address": "{broken", "primary_naics": None, "employee_count": 7},
    ]
    path = tmp_path / "c.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows))

    df = load_companies(path)

    assert len(df) == 3  # one exact copy dropped
    assert df.address[0]["country_code"] == "ro"
    assert df.primary_naics[1] == "not a dict"
    assert df.address[2] is None
    assert df.employee_count.isna().tolist() == [True, False, False]
    assert df.id.tolist() == ["a.ro", "a.com", "C"]
