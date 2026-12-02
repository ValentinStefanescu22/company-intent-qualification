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
