"""Find judges who appeared on the free dance panel at multiple F/B Cizeron events."""
import json

with open("data/2526_detailed_scores.json") as f:
    competitions = json.load(f)

# judge_slug -> {name, country, events: [(comp_name, date)]}
judge_events: dict[str, dict] = {}

for comp in competitions:
    fd = comp.get("segments", {}).get("free_dance")
    if not fd:
        continue
    judges = fd.get("judges", [])
    for j in judges:
        slug = j["slug"]
        if slug not in judge_events:
            judge_events[slug] = {
                "name": j["name"],
                "country": j["country"],
                "events": [],
            }
        judge_events[slug]["events"].append((comp["name"], comp["date"]))

# Filter to judges at 2+ events
repeat_judges = {
    slug: info
    for slug, info in judge_events.items()
    if len(info["events"]) >= 2
}

print(f"Total competitions with free dance: {sum(1 for c in competitions if 'free_dance' in c.get('segments', {}))}")
print(f"Total unique judges on free dance panels: {len(judge_events)}")
print(f"Judges appearing at 2+ events: {len(repeat_judges)}\n")

for slug, info in sorted(repeat_judges.items(), key=lambda x: -len(x[1]["events"])):
    print(f"{info['name']} ({info['country']}) — {len(info['events'])} events")
    for comp_name, date in info["events"]:
        print(f"  - {comp_name} ({date})")
    print()
