import re

from qualifier.llm import ask

# regions are fixed lists, so the model only names the region and the code expands it
EU = "at be bg hr cy cz dk ee fi fr de gr hu ie it lv lt lu mt nl pl pt ro sk si es se".split()
REGIONS = {
    "europe": EU + "gb ch no is li ua by md rs ba me mk al xk ad mc sm va tr".split(),
    "european_union": EU,
    "scandinavia": ["se", "no", "dk"],
    "nordics": ["se", "no", "dk", "fi", "is"],
    "dach": ["de", "at", "ch"],
    "benelux": ["be", "nl", "lu"],
    "north_america": ["us", "ca", "mx"],
}

PROMPT = """You turn a company search query into a structured filter. Only extract what the query says; never add conditions.

Example query: "Private dental clinic chains in Germany or the Nordics with over 50 employees and a strong reputation"
Example answer:
{{"countries": ["de"], "regions": ["nordics"],
  "numeric": [{{"field": "employee_count", "op": ">", "value": 50, "quote": "over 50 employees"}}],
  "is_public": false,
  "role": "A company that operates a chain of dental clinics providing dental care to patients.",
  "unverifiable": ["a strong reputation"]}}

Rules:
- countries: ISO 3166 alpha-2 codes (lowercase) of countries the query names. regions: regions it names, from the allowed list.
  Both empty if the query names no location.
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
    "required": ["countries", "regions", "numeric", "is_public", "role", "unverifiable"],
}


def _in_query(text, query):
    return text.strip().lower() in query.lower()


def parse_query(query):
    spec = ask(PROMPT.format(query=query), SCHEMA)
    # the model sometimes invents conditions; keep only what the query really says
    spec["numeric"] = [c for c in spec["numeric"] if re.search(r"\d", c["quote"]) and _in_query(c["quote"], query)]
    spec["unverifiable"] = [u for u in spec["unverifiable"] if _in_query(u, query)]
    countries = set()
    for c in spec.pop("countries"):
        c = c.lower()
        # the model sometimes puts a region in the country list ("eu" for Europe)
        countries |= set(REGIONS["europe"]) if c in ("eu", "europe") else set(REGIONS.get(c, [c]))
    for r in spec.pop("regions"):
        countries |= set(REGIONS[r])
    spec["countries"] = sorted(countries)
    return spec
