import json
from statistics import mean

with open("data/2526_detailed_scores.json") as f:
    data = json.load(f)

SLUG = "laurence_fournier_beaudry_guillaume_cizeron"

for comp in data:
    if comp["competition"] not in ("gpfra", "gpf"):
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
        print(f'{comp["name"]} ({comp["date"]})')
        print(f'  Total: {r["total_score"]}  |  {ranks.count(1)}/9 judges had FBG 1st')
        print(f'  Twizzle: {tw["name"]}  BV={tw["base_value"]}  Avg GOE={mean(goe_vals):.2f}')
        print(f'  GOE: {list(goe.values())}')
        print()
