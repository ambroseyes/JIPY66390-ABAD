import json,sys,collections
if len(sys.argv) != 2:
    sys.exit("Usage : resume_axe.py <resultats.json> (fichier produit par axe.js)")
try:
    with open(sys.argv[1], encoding="utf-8") as fichier:
        d = json.load(fichier)
except (OSError, json.JSONDecodeError) as erreur:
    sys.exit(f"Résultats illisibles ({sys.argv[1]}) : {erreur}")
agg=collections.defaultdict(lambda:{"pages":set(),"n":0,"ex":None,"impact":None,"aide":None,"tags":None})
deb=[r for r in d["resultats"] if r.get("debordement")]
for r in d["resultats"]:
    for v in r["violations"]:
        a=agg[v["id"]]; a["pages"].add((r["url"],r["theme"])); a["n"]+=v["n"]; a["ex"]=a["ex"] or (r["url"],v["exemple"]); a["impact"]=v["impact"]; a["aide"]=v["aide"]; a["tags"]=v["tags"]
print(d["navigateur"],d["version"],"pages",len(d["pages"]),"débordements",len(deb))
for k,a in sorted(agg.items(),key=lambda x:-len(x[1]["pages"])): print(f'{k:32} {a["impact"]:9} pages={len(a["pages"]):3} noeuds={a["n"]:4} {",".join(t for t in a["tags"] if t!="best-practice")[:30]:20} ex={a["ex"][0]} {a["ex"][1][:60]}')
