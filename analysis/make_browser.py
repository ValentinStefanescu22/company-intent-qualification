"""Writes data/browser.html, a searchable view of all companies.

It goes in data/ (gitignored) because it embeds the dataset.
"""
import ast
import json

rows = [json.loads(line) for line in open("data/companies.jsonl")]
for r in rows:
    for k in ("address", "primary_naics", "secondary_naics"):
        if isinstance(r.get(k), str):
            r[k] = ast.literal_eval(r[k])

PAGE = """<!doctype html><meta charset="utf-8"><title>Companies</title>
<style>
body{font:14px system-ui;margin:0;background:#f5f5f4;color:#1c1917}
header{position:sticky;top:0;background:#fff;padding:12px 16px;border-bottom:1px solid #ddd;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
input[type=search]{flex:1;min-width:260px;padding:7px 10px;font-size:14px}
main{padding:16px;display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:12px}
</style>
<header>
<input type="search" id="q" placeholder="Search name, description, offerings, NAICS... (all words must match)" autofocus>
<select id="cc"><option value="">All countries</option></select>
<label><input type="checkbox" id="pub"> public only</label>
<span id="n"></span>
</header>
<main id="list"></main>
<script>__CARD__</script>
<script>
const DATA = __DATA__;
const $ = id => document.getElementById(id);
const text = r => [r.operational_name, r.website, r.description, (r.primary_naics||{}).label,
  ...(r.core_offerings||[]), ...(r.target_markets||[]), ...(r.business_model||[])].join(' ').toLowerCase();
DATA.forEach(r => { r._t = text(r); r._cc = (r.address||{}).country_code || '?'; });
[...new Set(DATA.map(r => r._cc))].sort().forEach(c => $('cc').add(new Option(c.toUpperCase()+' ('+DATA.filter(r=>r._cc===c).length+')', c)));

function render() {
  const words = $('q').value.toLowerCase().split(/\\s+/).filter(Boolean);
  const hits = DATA.filter(r => (!$('cc').value || r._cc === $('cc').value) && (!$('pub').checked || r.is_public) && words.every(w => r._t.includes(w)));
  $('n').textContent = hits.length + ' / ' + DATA.length;
  $('list').replaceChildren(...hits.map(card));
}
['q', 'cc', 'pub'].forEach(id => $(id).addEventListener('input', render));
render();
</script>"""

with open("data/browser.html", "w") as f:
    page = PAGE.replace("__CARD__", open("analysis/card.js").read())
    f.write(page.replace("__DATA__", json.dumps(rows).replace("</", "<\\/")))
print(f"wrote data/browser.html ({len(rows)} companies)")
