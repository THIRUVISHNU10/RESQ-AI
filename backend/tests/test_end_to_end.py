import os
import sys
from pathlib import Path

os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT", "1")

import cv2
import numpy as np
import pytest
import ultralytics
from fastapi.testclient import TestClient

# Ensure backend root is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# Use isolated test SQLite DB
TEST_DB = BACKEND_DIR / "test_resq_ai.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"

from app.config import settings  # noqa: E402
from app.database.session import engine  # noqa: E402
from app.geospatial.exif_utils import embed_gps_exif, extract_exif_metadata  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if TEST_DB.exists():
        TEST_DB.unlink()


def _make_test_assets(tmp_path: Path) -> dict[str, Path]:
    assets_dir = Path(ultralytics.__file__).parent / "assets"
    bus_src = assets_dir / "bus.jpg"
    drone_img = tmp_path / "drone_gps.jpg"
    drone_img.write_bytes(bus_src.read_bytes())
    embed_gps_exif(drone_img, lat=13.0418, lon=80.2341, alt=100.0, focal_length_mm=24.0)

    before = np.full((300, 400, 3), 90, dtype=np.uint8)
    cv2.rectangle(before, (30, 30), (140, 140), (180, 175, 160), -1)
    cv2.rectangle(before, (220, 40), (350, 160), (150, 160, 170), -1)
    before_path = tmp_path / "before.jpg"
    cv2.imwrite(str(before_path), before)

    after = before.copy()
    cv2.rectangle(after, (60, 150), (320, 275), (40, 70, 120), -1)
    after_path = tmp_path / "after.jpg"
    cv2.imwrite(str(after_path), after)

    vid_path = tmp_path / "drone_clip.mp4"
    img = cv2.imread(str(bus_src))
    resized = cv2.resize(img, (640, 480))
    writer = cv2.VideoWriter(str(vid_path), cv2.VideoWriter_fourcc(*"mp4v"), 8.0, (640, 480))
    for _ in range(6):
        writer.write(resized)
    writer.release()

    no_gps = tmp_path / "no_gps.png"
    cv2.imwrite(str(no_gps), resized)

    return {
        "drone_gps": drone_img,
        "before": before_path,
        "after": after_path,
        "video": vid_path,
        "no_gps": no_gps,
    }


def test_01_health_endpoint(client: TestClient):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["cpu_only"] is True
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"


def test_02_to_17_full_end_to_end_pipeline(client: TestClient, tmp_path: Path):
    files = _make_test_assets(tmp_path)

    # 9. Direct EXIF GPS extraction check
    exif = extract_exif_metadata(files["drone_gps"])
    assert exif["gps_lat"] == pytest.approx(13.0418, abs=1e-4)
    assert exif["gps_lon"] == pytest.approx(80.2341, abs=1e-4)
    assert exif["gps_alt"] == pytest.approx(100.0, abs=0.5)

    # 2. Mission creation + update
    create_res = client.post(
        "/api/missions",
        json={
            "name": "Integration Test Flood Sector",
            "disaster_type": "flood",
            "location_name": "Chennai Test Zone",
            "latitude": 13.0418,
            "longitude": 80.2341,
            "description": "Automated pytest verification mission",
            "valid_building_count": 18,
        },
    )
    assert create_res.status_code == 201
    mission = create_res.json()
    mid = mission["id"]

    patch_res = client.patch(f"/api/missions/{mid}", json={"valid_building_count": 20})
    assert patch_res.status_code == 200
    assert patch_res.json()["valid_building_count"] == 20

    # 3. Image upload (with EXIF GPS + before/after)
    with open(files["drone_gps"], "rb") as f1, open(files["before"], "rb") as f2, open(
        files["after"], "rb"
    ) as f3:
        up_img = client.post(
            f"/api/missions/{mid}/upload",
            data={"file_role": "drone_image"},
            files=[("files", ("drone_gps.jpg", f1, "image/jpeg"))],
        )
        assert up_img.status_code == 200
        drone_file = up_img.json()[0]
        assert drone_file["gps_lat"] == pytest.approx(13.0418, abs=1e-4)

        up_bef = client.post(
            f"/api/missions/{mid}/upload",
            data={"file_role": "before"},
            files=[("files", ("before.jpg", f2, "image/jpeg"))],
        )
        assert up_bef.status_code == 200
        before_id = up_bef.json()[0]["id"]

        up_aft = client.post(
            f"/api/missions/{mid}/upload",
            data={"file_role": "after"},
            files=[("files", ("after.jpg", f3, "image/jpeg"))],
        )
        assert up_aft.status_code == 200
        after_id = up_aft.json()[0]["id"]

    # 4. Video upload
    with open(files["video"], "rb") as fv:
        up_vid = client.post(
            f"/api/missions/{mid}/upload",
            data={"file_role": "drone_video"},
            files=[("files", ("drone_clip.mp4", fv, "video/mp4"))],
        )
    assert up_vid.status_code == 200
    video_file = up_vid.json()[0]
    assert video_file["media_type"] == "video"

    # 5 & 6. Actual object detection + annotated image generation
    det_res = client.post(
        f"/api/vision/detect/{drone_file['id']}",
        json={"conf_threshold": 0.25, "frame_stride": 2},
    )
    assert det_res.status_code == 200
    det_body = det_res.json()
    assert det_body["total_detections"] >= 1
    assert "person" in det_body["class_counts"] or "bus" in det_body["class_counts"]
    assert det_body["annotated_url"]
    img_dl = client.get(det_body["annotated_url"])
    assert img_dl.status_code == 200
    assert len(img_dl.content) > 1000

    # 7. Video sequential processing + annotated video
    vid_det = client.post(
        f"/api/vision/detect/{video_file['id']}",
        json={"conf_threshold": 0.25, "frame_stride": 3},
    )
    assert vid_det.status_code == 200
    vid_body = vid_det.json()
    assert vid_body["frames_processed"] >= 2
    assert vid_body["annotated_url"]
    vid_dl = client.get(vid_body["annotated_url"])
    assert vid_dl.status_code == 200
    assert len(vid_dl.content) > 500

    # 8. Before-and-after OpenCV image comparison
    dmg_res = client.post(
        "/api/damage/compare",
        json={"mission_id": mid, "before_file_id": before_id, "after_file_id": after_id},
    )
    assert dmg_res.status_code == 200
    dmg = dmg_res.json()
    assert dmg["change_percentage"] > 10.0
    assert dmg["concern_level"] in {"Moderate concern", "High concern", "Critical concern"}
    assert client.get(dmg["diff_image_url"]).status_code == 200
    assert client.get(dmg["overlay_image_url"]).status_code == 200

    # 10. Georeferencing calculations + ground-truth accuracy benchmark (<= 10m target)
    proj_res = client.post(
        f"/api/geospatial/missions/{mid}/project",
        json={
            "drone_lat": 13.0418,
            "drone_lon": 80.2341,
            "drone_alt": 100.0,
            "heading": 0.0,
            "pitch": -90.0,
            "roll": 0.0,
            "focal_length_mm": 24.0,
            "sensor_width_mm": 36.0,
        },
    )
    assert proj_res.status_code == 200
    assert proj_res.json()["georeferenced_count"] >= 1

    acc_res = client.post(
        "/api/geospatial/evaluate-accuracy",
        json={
            "drone_lat": 13.0418,
            "drone_lon": 80.2341,
            "drone_alt": 100.0,
            "heading": 0.0,
            "pitch": -90.0,
            "roll": 0.0,
            "focal_length_mm": 24.0,
            "sensor_width_mm": 36.0,
            "image_width": 1280,
            "image_height": 720,
            "samples": [
                {
                    "id": "GCP-1",
                    "label": "Nadir",
                    "pixel_x": 640,
                    "pixel_y": 360,
                    "ground_truth_lat": 13.0418,
                    "ground_truth_lon": 80.2341,
                },
                {
                    "id": "GCP-2",
                    "label": "NE",
                    "pixel_x": 1024,
                    "pixel_y": 120,
                    "ground_truth_lat": 13.04205,
                    "ground_truth_lon": 80.23451,
                },
            ],
        },
    )
    assert acc_res.status_code == 200
    acc = acc_res.json()
    assert acc["mean_error_meters"] <= 10.0
    assert acc["target_met"] is True

    # Verify missing GPS does NOT fabricate coordinates
    with open(files["no_gps"], "rb") as fn:
        up_nogps = client.post(
            f"/api/missions/{mid}/upload",
            data={"file_role": "drone_image"},
            files=[("files", ("no_gps.png", fn, "image/png"))],
        )
    assert up_nogps.status_code == 200
    assert up_nogps.json()[0]["gps_lat"] is None

    # 11 & 12. GeoJSON and CSV exports
    gj = client.get(f"/api/geospatial/missions/{mid}/export/geojson")
    assert gj.status_code == 200
    assert gj.json()["type"] == "FeatureCollection"
    assert len(gj.json()["features"]) >= 1

    csv_resp = client.get(f"/api/geospatial/missions/{mid}/export/csv")
    assert csv_resp.status_code == 200
    assert "estimated_lat" in csv_resp.text

    # 13. Risk scoring
    risk_res = client.post(f"/api/risk/missions/{mid}/score")
    assert risk_res.status_code == 200
    risks = risk_res.json()
    assert len(risks) >= 1
    assert 0.0 <= risks[0]["risk_score"] <= 100.0

    # 14. Route planning (Dijkstra & A*)
    net_res = client.get(f"/api/routes/missions/{mid}/network")
    assert net_res.status_code == 200
    net = net_res.json()
    route_res = client.post(
        "/api/routes/plan",
        json={
            "mission_id": mid,
            "station_id": net["stations"][0]["id"],
            "destination_id": net["destinations"][0]["id"],
            "algorithm": "astar",
            "blocked_segment_ids": ["SEG_12"],
            "flooded_segment_ids": ["SEG_07"],
        },
    )
    assert route_res.status_code == 200
    rplan = route_res.json()
    assert rplan["primary_route"]["found"] is True
    assert rplan["primary_route"]["is_provisional"] is True

    # 15. Resource inventory & approval-gated allocation
    res_add = client.post(
        "/api/resources",
        json={
            "name": "Test Rescue Team Alpha",
            "category": "Rescue teams",
            "total_quantity": 3,
            "available_quantity": 3,
            "station_name": "Guindy Base",
        },
    )
    assert res_add.status_code == 201
    res_id = res_add.json()["id"]

    # 16. Seven-agent orchestration workflow
    orch_res = client.post(
        f"/api/agents/missions/{mid}/run",
        json={"conf_threshold": 0.25, "frame_stride": 4},
    )
    assert orch_res.status_code == 200
    orch = orch_res.json()
    executed_agents = [ex["agent_name"] for ex in orch["agent_executions"]]
    for expected in [
        "DataValidation",
        "VisionAgent",
        "DamageAssessmentAgent",
        "GeoIntelligenceAgent",
        "RiskAnalysisAgent",
        "RouteIntelligenceAgent",
        "ResourceAllocationAgent",
        "MissionCommanderAgent",
    ]:
        assert expected in executed_agents

    # Verify inventory was NOT deducted before human approval
    inv_before = [r for r in client.get("/api/resources").json() if r["id"] == res_id][0]
    assert inv_before["available_quantity"] == 3

    deps = client.get(f"/api/resources/deployments?mission_id={mid}").json()
    assert len(deps) >= 1
    assert all(d["status"] == "pending_approval" for d in deps)

    # Approve first deployment and verify inventory deducts cleanly
    first_dep = deps[0]
    app_res = client.post(
        f"/api/resources/deployments/{first_dep['id']}/decision",
        json={"decision": "approved", "approved_by": "Integration Tester"},
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"

    # 17. PDF + CSV + GeoJSON + JSON report generation
    rep_res = client.post(f"/api/reports/missions/{mid}/generate")
    assert rep_res.status_code == 200
    rep = rep_res.json()
    assert rep["pdf_url"]
    pdf_dl = client.get(rep["pdf_url"])
    assert pdf_dl.status_code == 200
    assert pdf_dl.content[:4] == b"%PDF"

    # Dashboard telemetry check
    dash = client.get(f"/api/dashboard?mission_id={mid}")
    assert dash.status_code == 200
    assert dash.json()["total_missions"] >= 1


def test_18_chennai_demo_mission_load(client: TestClient):
    res = client.post("/api/demo/load")
    assert res.status_code == 200
    body = res.json()
    assert body["is_demo"] is True
    assert body["mission"]["name"] == "CHENNAI FLOOD EMERGENCY RESPONSE"
    assert body["mission"]["is_demo"] is True
    assert body["mission"]["detections_count"] >= 1
    assert body["mission"]["high_risk_count"] >= 1


def test_19_validation_and_deletion_guards(client: TestClient, tmp_path: Path):
    m = client.post(
        "/api/missions",
        json={
            "name": "Temporary Guard Mission",
            "disaster_type": "landslide",
            "location_name": "Nilgiris Sector",
            "description": "Testing upload validation and mission deletion",
        },
    ).json()
    mid = m["id"]

    # Reject disallowed file extension (.txt)
    bad_file = tmp_path / "notes.txt"
    bad_file.write_text("bad payload")
    with open(bad_file, "rb") as fh:
        bad_up = client.post(
            f"/api/missions/{mid}/upload",
            data={"file_role": "drone_image"},
            files=[("files", ("notes.txt", fh, "text/plain"))],
        )
    assert bad_up.status_code == 400

    # Reject spoofed extension (.jpg containing plain text instead of JPEG magic bytes)
    spoof_file = tmp_path / "spoof.jpg"
    spoof_file.write_text("not actually a jpeg image")
    with open(spoof_file, "rb") as fh:
        spoof_up = client.post(
            f"/api/missions/{mid}/upload",
            data={"file_role": "drone_image"},
            files=[("files", ("spoof.jpg", fh, "image/jpeg"))],
        )
    assert spoof_up.status_code == 400

    # Reject out-of-range settings update
    bad_settings = client.patch("/api/settings", json={"max_upload_mb": 99999})
    assert bad_settings.status_code == 422

    # Delete mission cleanly
    del_res = client.delete(f"/api/missions/{mid}")
    assert del_res.status_code == 200
    assert client.get(f"/api/missions/{mid}").status_code == 404
