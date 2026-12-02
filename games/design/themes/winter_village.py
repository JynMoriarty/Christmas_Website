from .scenes import landscape_artwork


def build_winter_village_composition(geometry):
    composition = landscape_artwork(geometry, "winter_village")
    homes = [
        {"x": -50, "y": 3, "scale": 0.84, "wall": "#806451", "roof": "#153C2C"},
        {"x": 46, "y": 2, "scale": 0.91, "wall": "#A36950", "roof": "#79532F"},
        {"x": -29, "y": 25, "scale": 0.9, "wall": "#68252F", "roof": "#543A2B"},
        {"x": 33, "y": 31, "scale": 0.73, "wall": "#426459", "roof": "#543A2B"},
    ]
    homes.extend(
        {"x": extension["x"], "y": 27 if extension["outer"] else 20,
         "scale": 0.56 if extension["outer"] else 0.59,
         "wall": "#79532F" if extension["outer"] else "#68252F", "roof": "#153C2C"}
        for extension in composition["extensions"]
    )
    return {
        **composition,
        "homes": homes,
    }
