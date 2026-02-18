import json
from statistics import mean

with open("data/2526_detailed_scores.json") as f:
    data = json.load(f)

SLUG = "laurence_fournier_beaudry_guillaume_cizeron"

print("ALL FBG TWIZZLES THIS SEASON")
print("=" * 80)
print(f"{'Event':<35s} {'Element':<22s} {'BV':>5s} {'Avg GOE':>8s} {'GOEs'}")
print("-" * 80)

for comp in data:
    fd = comp.get("segments", {}).get("free_dance")
    if not fd:
        continue
    for r in fd["skaters"]:
        if r["slug"] != SLUG:
            continue
        tw = [el for el in r["elements"] if "SyTw" in el["name"]]
        if not tw:
            continue
        tw = tw[0]
        goe_vals = list(tw["goe"].values())
        avg = mean(goe_vals)
        flag = ""
        # Check for level drops
        name = tw["name"]
        if "W2" in name or "W3" in name or "M2" in name or "M3" in name:
            flag = "  <-- LEVEL DROP"
        if avg < 3.0:
            flag += "  <-- LOW GOE"
        print(f"{comp['name'][:34]:<35s} {name:<22s} {tw['base_value']:>5.2f} {avg:>+8.2f} {goe_vals}{flag}")
