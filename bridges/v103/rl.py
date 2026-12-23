import json
for k in ('ajka','ajka_ext','bakony2','papa','veszprem'):
    d=json.load(open('cache_%s/mly_open_guardrails.json'%k)); h=json.load(open('cache_%s/mly_open_guardrail_hits.json'%k))
    print(k,len(d),str(d[:1])[:300]); print('   hits',type(h),[ (str(a)[:60],len(b) if hasattr(b,'__len__') else b) for a,b in (h.items() if isinstance(h,dict) else enumerate(h))])
