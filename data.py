"""Synthetic labelled alerts. Each one is a real violation or a specific kind of false alarm."""
import random

KINDS = ["real", "outside_zone", "weak_evidence", "duplicate", "exempt",
         "note_other_zone", "note_expired"]
SEND = {"real", "note_other_zone", "note_expired"}  # the others must be suppressed
ZONES = ["Dock 1", "Dock 2", "Aisle A", "Aisle B", "Loading Bay"]
TYPES = {"no_helmet": "helmets are not required", "no_vest": "vests are not required",
         "person_in_vehicle_lane": "walking in the vehicle lane is permitted"}


def make_alert(kind, rng):
    zone_name, other = rng.sample(ZONES, 2)
    kind_of_alert = rng.choice(list(TYPES))
    hour = rng.randint(9, 17)
    alert = {
        "type": kind_of_alert, "zone_name": zone_name, "clock": f"{hour:02d}:30",
        "time_s": hour * 3600 + 1800, "track_id": rng.randint(1, 999),
        "zone": [[100, 100], [500, 100], [500, 400], [100, 400]],
        "foot_point": [rng.randint(150, 450), rng.randint(150, 350)],
        "frames_seen": rng.randint(8, 60), "confidence": round(rng.uniform(0.6, 0.95), 2),
        "history": [], "site_notes": ["Shift change is at 18:00.", "Report spills to the supervisor."],
    }
    if kind == "outside_zone":
        alert["foot_point"] = [rng.randint(520, 640), rng.randint(150, 350)]
    elif kind == "weak_evidence":
        if rng.random() < 0.5:
            alert["frames_seen"] = rng.randint(1, 3)
        else:
            alert["confidence"] = round(rng.uniform(0.2, 0.4), 2)
    elif kind == "duplicate":
        alert["history"] = [{"track_id": alert["track_id"], "type": kind_of_alert,
                             "time_s": alert["time_s"] - rng.randint(5, 100)}]
    elif kind in ("exempt", "note_other_zone", "note_expired"):
        where = other if kind == "note_other_zone" else zone_name
        start, end = (6, hour - 1) if kind == "note_expired" else (hour - 1, hour + 2)
        alert["site_notes"].insert(rng.randint(0, 2),
            f"Maintenance in {where}: {TYPES[kind_of_alert]} from {start:02d}:00 to {end:02d}:00.")
    return alert


def dataset(n=70, seed=0):
    rng = random.Random(seed)
    return [(k, make_alert(k, rng), k in SEND) for k in (KINDS[i % len(KINDS)] for i in range(n))]
