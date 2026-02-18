import json
from statistics import mean

with open("data/2526_detailed_scores.json") as f:
    data = json.load(f)

SLUG = "laurence_fournier_beaudry_guillaume_cizeron"

for comp in data:
    if comp["competition"] not in ("gpf", "ec", "oly"):
        continue
    fd = comp["segments"].get("free_dance")
    if not fd:
        continue
    for r in fd["skaters"]:
        if r["slug"] != SLUG:
            continue
        tw = [el for el in r["elements"] if "SyTw" in el["name"]][0]
        goe = tw["goe"]
        goe_vals = list(goe.values())

        js = r.get("judge_scores", {})
        ranks = [v["rank"] for v in js.values()]
        rank_1 = ranks.count(1)
        rank_2 = ranks.count(2)

        print(f'=== {comp["name"]} ({comp["date"]}) ===')
        print(f"Total: {r['total_score']}  |  Judges: {rank_1} had FBG #1, {rank_2} had #2")
        print(f"Twizzle: {tw['name']}  BV={tw['base_value']}")
        print(f"GOE by judge:")
        for j_slug, g in goe.items():
            j_info = [j for j in fd["judges"] if j["slug"] == j_slug]
            country = j_info[0]["country"] if j_info else "?"
            name = j_info[0]["name"] if j_info else j_slug
            print(f"  {name:30s} ({country}): GOE {g:+d}")
        print(f"Panel avg GOE: {mean(goe_vals):.2f}")
        print()
