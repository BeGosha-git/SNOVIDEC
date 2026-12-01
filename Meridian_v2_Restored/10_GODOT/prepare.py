"""Build a self-contained Godot resource from the delivery's common world file."""
import json
from pathlib import Path

here = Path(__file__).resolve().parent
source = here.parent / "02_WORLD" / "city.json"
city = json.loads(source.read_bytes())
buildings = [{k: b[k] for k in (
    "id", "footprint_xy", "base_z_m", "roof_z_m", "roof_type", "roof_rise_m", "state", "geometry_source"
)} for b in city["buildings"]]
streets = [{"id":s["id"], "name_ru":s["name_ru"], "segments":[
    {"width_m":e["width_m"], "polyline_xyz":e["polyline_xyz"], "type":e["type"]}
    for e in s["segments"]
]} for s in city["streets"]]
openings = []
cards = here.parent / "Original" / "Project" / "03_BUILDINGS" / "cards"
for path in sorted(cards.glob("B*.md")):
    section = path.read_text(encoding="utf-8").split("## Все двери и окна", 1)[1].split("## Все лестницы", 1)[0]
    for line in section.splitlines():
        if line.startswith("- {"):
            opening = json.loads(line[2:])
            if opening["edge"] != "internal":
                openings.append([path.stem, opening["kind"], opening["world_xyz"], opening["width_m"], opening["height_m"]])
assert len(list(cards.glob("B*.md"))) == 81 and openings
census_paths = json.loads((here.parent/"Original/Project/00_HANDOFF/TRANSFER_VALIDATION.json").read_bytes())["intentional_changed_source_paths"]
census_ids = sorted(Path(name).stem.split("_")[0] for name in census_paths if "/complete_jobs/npc/" in name)
assert len(set(census_ids)) == len(census_ids) == 960
assert len(buildings) == 1111 and len(streets) == 53
assert sum(len(s["segments"]) for s in streets) == 1220
assert all(len(b["footprint_xy"]) >= 3 for b in buildings)
payload = {"coordinate_system":"X east, Y north, Z up, metres","buildings":buildings,"streets":streets,
           "openings":openings,"census_ids":census_ids}
with (here / "city_geometry.json").open("w", encoding="utf-8", newline="\n") as out:
    json.dump(payload, out, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    out.write("\n")
print(f"{len(buildings)} buildings; {len(streets)} streets; {len(openings)} exterior opening markers")
