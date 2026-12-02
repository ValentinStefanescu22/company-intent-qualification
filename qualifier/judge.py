import math

from qualifier.llm import ask

PROMPT = """You compare a company's profile with what a search query is looking for.

Query: "{query}"
Wanted: {role}
Location, size, founding year and stock listing are checked elsewhere. Ignore them.{unverifiable}

First say in a few words what the company itself mainly does, based only on its profile.
Trust what the description and offerings say over hints in the name.
Then pick the relation between that main business and what is wanted:
- core: what the company mainly sells or does is the wanted thing. Read broad categories inclusively:
  any kind of company in the wanted category counts.
- secondary: the wanted thing is clearly named among what it sells, but its main business is something else.
- generic: its main business is the wanted kind of thing, but the query also names a specific customer, niche or channel
  (such as online or software-based delivery for fintech, SaaS or e-commerce) and the profile doesn't show that part.
- serves: its customers are companies of the wanted kind, but what it sells them is something else
  (equipment, materials, software, consulting, contract work). Needing or using the wanted thing also counts here.
- unrelated: anything else, including companies that only share a topic or a keyword with the query.

Examples from other industries:
- "Bakeries": a bakery chain is core; a supermarket with an in-store bakery is secondary; an oven maker or a flour mill
  is serves; a food-safety consultancy is serves; a wedding planner is unrelated.
- "Suppliers of tires for truck makers": a truck tire maker is core; a general rubber goods maker is generic;
  a truck dealer is unrelated.
- "Online clothing retailers": an online-only fashion shop is core; a department store chain that also sells online is
  secondary; a clothing factory with no shop is unrelated.

Use only the profile. Facts you know about this specific company from elsewhere don't count.

Company profile:
{profile}
"""

SCHEMA = {
    "type": "object",
    "properties": {
        "main_business": {"type": "string"},
        "relation": {"enum": ["core", "generic", "secondary", "serves", "unrelated"]},
        "field": {"enum": ["description", "core_offerings", "primary_naics", "secondary_naics",
                           "business_model", "target_markets", "operational_name"]},
    },
    "required": ["main_business", "relation", "field"],
}

LABELS = {"core": "match", "generic": "partial", "secondary": "partial", "serves": "no", "unrelated": "no"}

# Sectors that mostly sell to other industries: software and data, payment processing, consulting and other
# professional services, business support, machinery. A "core" verdict for one of these is where the fast judge most
# often mistakes serving an industry for being in it, so those verdicts are judged again in thinking mode.
SUPPLIER_NAICS = ("51", "5223", "54", "56", "333")


def _clean(v):
    return v is not None and not (isinstance(v, float) and math.isnan(v))


def profile(row):
    naics = lambda n: n.get("label") if isinstance(n, dict) else None
    secondary = row.secondary_naics if isinstance(row.secondary_naics, list) else [row.secondary_naics]
    fields = {
        "operational_name": row.operational_name,
        "description": row.description,
        "core_offerings": row.core_offerings,
        "primary_naics": naics(row.primary_naics),
        "secondary_naics": [naics(n) for n in secondary if naics(n)] or None,
        "business_model": row.business_model,
        "target_markets": row.target_markets,
    }
    return "\n".join(f"{k}: {', '.join(v) if isinstance(v, list) else v}" for k, v in fields.items() if _clean(v))


def judge(query, spec, row):
    unverifiable = ""
    if spec["unverifiable"]:
        parts = "; ".join(spec["unverifiable"])
        unverifiable = f"\nNo profile can show these parts of the query, so don't hold their absence against the company: {parts}."
    prompt = PROMPT.format(query=query, role=spec["role"], unverifiable=unverifiable, profile=profile(row))
    v = ask(prompt, SCHEMA)
    rechecked = False
    code = row.primary_naics.get("code", "") if isinstance(row.primary_naics, dict) else ""
    if v["relation"] == "core" and code.startswith(SUPPLIER_NAICS):
        v, rechecked = ask(prompt, SCHEMA, think=True), True
    reason = f"Mainly: {v['main_business']} ({v['relation']}, from {v['field']}{', rechecked' if rechecked else ''})"
    return {"label": LABELS[v["relation"]], "reason": reason, "field": v["field"], "relation": v["relation"],
            "rechecked": rechecked}
