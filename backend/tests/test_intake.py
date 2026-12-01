"""Pure-decision tests for donated-disc intake claims and route wiring."""
from domain.label_metric import closest, metric, mirror_hash
from domain.registrations import MAX_SCORE, MIN_MARGIN, evaluate

BEST = {"code": "DISC-TIDE", "orientation": "face", "distance": 0.10}
TARGET = {"code": "DISC-TIDE", "physical_ring": "RING-TIDE"}
RING_OK = {"physical_ring": "RING-TIDE"}


def test_claim_when_label_and_ring_agree():
    assert evaluate(BEST, MIN_MARGIN, RING_OK, TARGET, None) == "claimed"


def test_thresholds_are_inclusive():
    assert evaluate({**BEST, "distance": MAX_SCORE}, MIN_MARGIN, RING_OK, TARGET, None) == "claimed"
    assert evaluate({**BEST, "distance": MAX_SCORE + 0.001}, MIN_MARGIN, RING_OK, TARGET, None) == "label_uncertain"
    assert evaluate(BEST, MIN_MARGIN - 0.001, RING_OK, TARGET, None) == "label_uncertain"


def test_uncertain_label_holds_before_other_checks():
    weak = {**BEST, "distance": 0.9}
    assert evaluate(weak, 0.0, RING_OK, TARGET, {"registration_code": "REG-OTHER"}) == "label_uncertain"


def test_recognised_disc_must_match_witnessed_ring():
    wrong_box = {"physical_ring": "RING-DOCK"}
    assert evaluate(BEST, MIN_MARGIN, wrong_box, TARGET, None) == "ring_mismatch"


def test_second_claim_on_same_disc_holds():
    rival = {"registration_code": "REG-RIVAL"}
    assert evaluate(BEST, MIN_MARGIN, RING_OK, TARGET, rival) == "accession_claimed"
    assert evaluate(BEST, MIN_MARGIN, {"physical_ring": "RING-DOCK"}, TARGET, rival) == "accession_claimed"


class FakeConn:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, *_args):
        return self

    def fetchall(self):
        return self.rows


def inventory():
    return [
        {"code": "DISC-TIDE", "prototype_hex": "84f0330fa55a1c72", "radial_landmarks": [.12, .42, .75, .88, .56, .17]},
        {"code": "DISC-DOCK", "prototype_hex": "33cc5a8100ff6e99", "radial_landmarks": [.68, .25, .38, .20, .61, .74]},
    ]


def sample_for(hex_value, radii):
    return {"label_hex": hex_value, "radii": radii}


def test_orientation_distinguishes_face_from_mirrored():
    conn = FakeConn(inventory())
    tide = inventory()[0]
    face = sample_for(tide["prototype_hex"], tide["radial_landmarks"])
    ranked, _ = closest(conn, face)
    assert ranked[0]["code"] == "DISC-TIDE" and ranked[0]["orientation"] == "face"
    mirrored = sample_for(mirror_hash(tide["prototype_hex"]), tide["radial_landmarks"][::-1])
    ranked, _ = closest(conn, mirrored)
    assert ranked[0]["code"] == "DISC-TIDE" and ranked[0]["orientation"] == "mirrored"
    assert ranked[0]["distance"] == 0.0


def test_metric_weights_hash_and_landmarks():
    row = inventory()[0]
    exact = metric(sample_for(row["prototype_hex"], row["radial_landmarks"]), row["prototype_hex"], row["radial_landmarks"])
    assert exact == 0.0


def test_new_intake_routes_are_mounted():
    import main
    paths = {(route.path, method) for route in main.app.routes for method in getattr(route, "methods", set())}
    for method, path in [
        ("POST", "/registrations"),
        ("GET", "/registrations/{code}"),
        ("POST", "/registrations/{code}/labels"),
        ("POST", "/registrations/{code}/ring-checks"),
        ("POST", "/registrations/{code}/recheck"),
        ("GET", "/registrations/{code}/claim"),
    ]:
        assert (path, method) in paths, f"missing route {method} {path}"
    main.app.openapi()
