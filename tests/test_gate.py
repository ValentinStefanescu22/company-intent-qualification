from types import SimpleNamespace

from qualifier.pipeline import gate

SPEC = {
    "countries": ["se", "no", "dk"],
    "is_public": None,
    "numeric": [{"field": "year_founded", "op": ">", "value": 2018}, {"field": "employee_count", "op": "<", "value": 200}],
}


def company(cc="se", year=2020, employees=10):
    return SimpleNamespace(address={"country_code": cc} if cc else None, is_public=False,
                           year_founded=year, employee_count=employees)


def test_gate():
    assert gate(company(), SPEC) == ([], [])
    assert gate(company(cc="fi"), SPEC) == (["country"], [])
    assert gate(company(year=2018), SPEC) == (["year_founded"], [])  # "after 2018" excludes 2018
    assert gate(company(year=float("nan"), employees=None), SPEC) == ([], ["year_founded", "employee_count"])
    assert gate(company(cc=None, employees=500), SPEC) == (["employee_count"], ["country"])


def test_regions():
    from qualifier.parser import REGIONS
    assert "ro" in REGIONS["eastern_europe"] and "gb" in REGIONS["western_europe"]
    assert not set(REGIONS["eastern_europe"]) & set(REGIONS["western_europe"])
    for name, codes in REGIONS.items():
        assert all(len(c) == 2 and c.islower() for c in codes), name


def test_number():
    from qualifier.parser import _number
    assert _number("revenue over $50 million") == 50e6
    assert _number("at least 1B revenue") == 1e9
    assert _number("above 10,000 employees") == 10000
    assert _number("founded after 2018") == 2018
    assert _number("fewer than 200 employees") == 200
    assert _number("more than 2.5bn in revenue") == 2.5e9
