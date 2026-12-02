import re

from qualifier.llm import ask

# regions are fixed lists, so the model only names the region and the code expands it
EU = "at be bg hr cy cz dk ee fi fr de gr hu ie it lv lt lu mt nl pl pt ro sk si es se".split()
EUROPE = EU + "gb ch no is li ua by md rs ba me mk al xk ad mc sm va tr".split()
# Regions people define differently are drawn wide on purpose: a company the gate drops wrongly is lost for good,
# one it keeps wrongly still has to get past the judge.
EASTERN_EUROPE = "by bg cz hu md pl ro ru sk ua ee lv lt al ba hr me mk rs si xk".split()
REGIONS = {
    "europe": EUROPE,
    "european_union": EU,
    "eastern_europe": EASTERN_EUROPE,
    "western_europe": [c for c in EUROPE if c not in EASTERN_EUROPE and c != "tr"],
    "northern_europe": "dk ee fi is ie lv lt no se gb".split(),
    "southern_europe": "al ad ba hr gr it mt me mk pt sm rs si es va xk cy".split(),
    "central_europe": "at ch cz de hu li pl sk si".split(),
    "scandinavia": ["se", "no", "dk"],
    "nordics": ["se", "no", "dk", "fi", "is"],
    "dach": ["de", "at", "ch"],
    "benelux": ["be", "nl", "lu"],
    "baltics": ["ee", "lv", "lt"],
    "north_america": ["us", "ca", "mx"],
    "latin_america": "mx br ar cl co pe ve ec bo py uy cr pa gt hn sv ni do cu".split(),
    "asia": "cn in jp kr sg id vn tw hk th my ph pk bd lk np kh la mm mn kz uz".split(),
    "middle_east": "ae sa qa kw bh om il jo lb iq ir sy ye tr".split(),
    "oceania": ["au", "nz"],
}

PROMPT = """You turn a company search query into a structured filter. Only extract what the query says; never add conditions.

Example query: "Private dental clinic chains in Germany or the Nordics with over 50 employees and a strong reputation"
Example answer:
{{"countries": ["de"], "regions": ["nordics"], "other_regions": [],
  "numeric": [{{"field": "employee_count", "op": ">", "value": 50, "quote": "over 50 employees"}}],
  "is_public": false,
  "role": "A company that operates a chain of dental clinics providing dental care to patients.",
  "unverifiable": ["a strong reputation"]}}

Rules:
- countries: ISO 3166 alpha-2 codes (lowercase) of countries the query names. regions: regions it names, from the allowed list.
  other_regions: the exact words of any region the query names that is not in the allowed list; never turn those into
  countries yourself. All three empty if the query names no location.
- numeric: only conditions the query states with a number, on employee_count, revenue (US dollars) or year_founded.
  "quote" is the exact words from the query. Read bounds literally: "after 2018" is year_founded >= 2019.
- is_public: true for publicly listed (stock exchange) companies, false for private ones, null if the query doesn't say.
- role: one sentence starting with "A company that", describing what a matching company itself does.
  Leave out location, size, age and listing status. For supplier queries, describe the supplier and what it supplies to whom.
- unverifiable: exact words from the query that no company profile could show (how fast it grows, which software it uses,
  its reputation). What the company does, sells, or whom it serves or competes with is never unverifiable.
  Empty list if there are none.

Query: "{query}"
"""

SCHEMA = {
    "type": "object",
    "properties": {
        "countries": {"type": "array", "items": {"type": "string"}},
        "regions": {"type": "array", "items": {"enum": list(REGIONS)}},
        "other_regions": {"type": "array", "items": {"type": "string"}},
        "numeric": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "field": {"enum": ["employee_count", "revenue", "year_founded"]},
                    "op": {"enum": [">", ">=", "<", "<="]},
                    "value": {"type": "number"},
                    "quote": {"type": "string"},
                },
                "required": ["field", "op", "value", "quote"],
            },
        },
        "is_public": {"type": ["boolean", "null"]},
        "role": {"type": "string"},
        "unverifiable": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["countries", "regions", "other_regions", "numeric", "is_public", "role", "unverifiable"],
}


def _in_query(text, query):
    return text.strip().lower() in query.lower()


SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mn": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9}


def _number(text):
    """'over $50 million' -> 50000000, 'above 10,000 employees' -> 10000, 'founded after 2018' -> 2018"""
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*(thousand|million|billion|mn|bn|k|m|b)?\b", text, re.I)
    if not m:
        return None
    return float(m.group(1).replace(",", "")) * SCALE.get((m.group(2) or "").lower(), 1)


def parse_query(query):
    spec = ask(PROMPT.format(query=query), SCHEMA)
    # the model sometimes invents conditions; keep only what the query really says
    spec["numeric"] = [c for c in spec["numeric"] if re.search(r"\d", c["quote"]) and _in_query(c["quote"], query)]
    for c in spec["numeric"]:
        # the number comes from the query's own words: the model drops units ("$50 million" as 50)
        n = _number(c["quote"])
        if n is not None:
            c["value"] = n
        # inclusive bounds the model reads as strict ("at least 1B" as > 1B)
        if re.search(r"at least|or more|minimum|no less than", c["quote"], re.I):
            c["op"] = ">="
        elif re.search(r"at most|or less|or fewer|maximum|up to|no more than", c["quote"], re.I):
            c["op"] = "<="
    spec["unverifiable"] = [u for u in spec["unverifiable"] if _in_query(u, query)]
    countries = set()
    for c in spec.pop("countries"):
        c = c.lower()
        # the model sometimes puts a region in the country list ("eu" for Europe)
        countries |= set(REGIONS["europe"]) if c in ("eu", "europe") else set(REGIONS.get(c, [c]))
    for r in spec.pop("regions"):
        countries |= set(REGIONS[r])
    spec["countries"] = sorted(countries)
    # a region we have no list for: filtering on a guessed list could silently drop every real answer,
    # so location isn't filtered at all and the output says so
    spec["unchecked_regions"] = [r for r in spec.pop("other_regions") if _in_query(r, query)]
    if spec["unchecked_regions"]:
        spec["countries"] = []
    return spec
