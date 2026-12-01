// Company card, shared by the data browser and the labeling page.
document.head.append(Object.assign(document.createElement('style'), {textContent: `
.c{background:#fff;border:1px solid #e7e5e4;border-radius:8px;padding:12px}
.c h3{margin:0 0 2px;font-size:15px}.m{color:#57534e;font-size:12.5px;margin:2px 0}
.t{display:inline-block;background:#f0f0ef;border-radius:4px;padding:1px 6px;margin:2px 2px 0 0;font-size:12px}
.miss{color:#b45309}.pub{background:#dbeafe}p{margin:8px 0 0;line-height:1.45}
`}));

const fmt = v => v == null ? null : v >= 1e9 ? (v/1e9).toFixed(1)+'B' : v >= 1e6 ? (v/1e6).toFixed(1)+'M' : Math.round(v).toLocaleString();

function el(tag, cls, txt) { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; }
function field(label, v) { return v == null ? el('span', 'miss', label+': missing') : el('span', '', label+': '+v); }

function card(r) {
  const c = el('div', 'c'), a = r.address || {}, n = r.primary_naics || {};
  c.append(el('h3', '', r.operational_name || '(no name)'));
  c.append(el('div', 'm', [r.website, [a.town, a.region_name, (a.country_code||'').toUpperCase()].filter(Boolean).join(', ')].filter(Boolean).join(' · ')));
  const nums = el('div', 'm');
  [field('year_founded', r.year_founded && Math.round(r.year_founded)), field('employee_count', fmt(r.employee_count)), field('revenue', fmt(r.revenue))]
    .forEach((s, i) => { if (i) nums.append(' · '); nums.append(s); });
  nums.append(' · '); nums.append(r.is_public == null ? el('span', 'miss', 'is_public: missing') : el('span', r.is_public ? 't pub' : '', 'is_public: ' + r.is_public));
  c.append(nums);
  c.append(el('div', 'm', 'primary_naics: ' + (n.code||'?') + ' – ' + (n.label||'?')));
  const tags = (label, xs) => { if (!xs || !xs.length) return; const d = el('div', 'm', label+': '); xs.forEach(x => d.append(el('span', 't', x))); c.append(d); };
  tags('business_model', r.business_model); tags('target_markets', r.target_markets); tags('core_offerings', r.core_offerings);
  if (r.secondary_naics) tags('secondary_naics', [].concat(r.secondary_naics).map(n => n.code + ' – ' + n.label));
  c.append(el('p', '', r.description || ''));
  return c;
}
