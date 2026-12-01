from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

import cv2
import numpy as np
import ultralytics
from sqlalchemy.orm import Session

from app.config import settings
from app.database.models import (
    GeospatialRecord,
    Mission,
    RescueResource,
    UploadedFile,
)
from app.geospatial.exif_utils import embed_gps_exif, extract_exif_metadata
from app.orchestration.workflow import run_mission_workflow
from app.services.report_generator import generate_mission_report_bundle

DATASETS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "datasets"


def _ensure_demo_assets() -> Dict[str, Path]:
    """Creates deterministic Chennai Flood Demo imagery & short drone video in datasets/."""
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    before_path = DATASETS_DIR / "demo_chennai_before.jpg"
    after_path = DATASETS_DIR / "demo_chennai_after.jpg"
    drone_img_path = DATASETS_DIR / "demo_chennai_drone.jpg"
    drone_vid_path = DATASETS_DIR / "demo_chennai_drone.mp4"

    if not before_path.exists() or not after_path.exists():
        # Create realistic 800x500 aerial baseline urban grid (roads, rooftops, greenery)
        h, w = 500, 800
        before = np.zeros((h, w, 3), dtype=np.uint8)
        before[:, :] = (65, 92, 62)  # Urban parks / vegetation base (BGR)

        # Paved arterial roads
        cv2.rectangle(before, (0, 210), (w, 270), (75, 78, 82), -1)
        cv2.rectangle(before, (340, 0), (410, h), (75, 78, 82), -1)
        cv2.line(before, (0, 240), (w, 240), (180, 180, 170), 2)

        # Building rooftops (high-contrast urban blocks)
        blocks = [
            (40, 40, 180, 160, (175, 168, 155)),
            (210, 55, 310, 175, (145, 152, 162)),
            (445, 35, 600, 170, (190, 175, 160)),
            (630, 60, 760, 185, (160, 165, 170)),
            (50, 300, 205, 445, (182, 172, 158)),
            (230, 310, 320, 460, (150, 160, 170)),
            (440, 295, 610, 450, (172, 165, 150)),
            (640, 315, 765, 455, (155, 162, 168)),
        ]
        for x1, y1, x2, y2, col in blocks:
            cv2.rectangle(before, (x1, y1), (x2, y2), col, -1)
            cv2.rectangle(before, (x1, y1), (x2, y2), (95, 95, 95), 2)
            # Rooftop AC/solar detail for ORB keypoints
            cv2.rectangle(before, (x1 + 15, y1 + 15), (x1 + 45, y1 + 40), (110, 118, 125), -1)

        # Subtle sensor grain
        rng = np.random.default_rng(42)
        noise = rng.integers(-6, 7, size=before.shape, dtype=np.int16)
        before = np.clip(before.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        cv2.imwrite(str(before_path), before, [cv2.IMWRITE_JPEG_QUALITY, 92])

        # After-disaster flood inundation across low-lying South/East roads and courtyards
        after = before.copy()
        flood_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.ellipse(flood_mask, (420, 330), (290, 145), -8, 0, 360, 255, -1)
        cv2.ellipse(flood_mask, (180, 250), (150, 70), 5, 0, 360, 255, -1)
        # Muddy brown-teal floodwater color (BGR)
        water_layer = np.zeros_like(after)
        water_layer[:, :] = (98, 112, 132)
        ripple = rng.integers(-10, 11, size=after.shape, dtype=np.int16)
        water_layer = np.clip(water_layer.astype(np.int16) + ripple, 0, 255).astype(np.uint8)
        alpha = (flood_mask > 0)[..., None].astype(np.float32) * 0.78
        after = np.uint8(after.astype(np.float32) * (1.0 - alpha) + water_layer.astype(np.float32) * alpha)

        # Add debris/disruption patches on rooftops in flood zone
        cv2.rectangle(after, (460, 315), (565, 395), (82, 95, 115), -1)
        cv2.imwrite(str(after_path), after, [cv2.IMWRITE_JPEG_QUALITY, 92])

    if not drone_img_path.exists():
        assets_dir = Path(ultralytics.__file__).parent / "assets"
        src_bus = assets_dir / "bus.jpg"
        if src_bus.exists():
            frame = cv2.imread(str(src_bus))
        else:
            frame = np.full((720, 1080, 3), 80, dtype=np.uint8)
        cv2.imwrite(str(drone_img_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 94])
        # Embed real Chennai Velachery EXIF GPS + altitude + focal length
        embed_gps_exif(
            drone_img_path,
            lat=12.9756,
            lon=80.2207,
            alt=95.0,
            focal_length_mm=24.0,
        )

    if not drone_vid_path.exists():
        img = cv2.imread(str(drone_img_path))
        ih, iw = img.shape[:2]
        out_w, out_h = 640, 480
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(drone_vid_path), fourcc, 10.0, (out_w, out_h))
        for i in range(15):
            # Subtle UAV hover pan across scene
            dx = int((i / 14.0) * max(0, iw - out_w))
            dy = int((i / 14.0) * max(0, ih - out_h) * 0.4)
            crop = img[dy : dy + out_h, dx : dx + out_w]
            if crop.shape[0] != out_h or crop.shape[1] != out_w:
                crop = cv2.resize(img, (out_w, out_h))
            writer.write(crop)
        writer.release()

    return {
        "before": before_path,
        "after": after_path,
        "drone_image": drone_img_path,
        "drone_video": drone_vid_path,
    }


def _seed_demo_inventory(db: Session) -> None:
    existing = db.query(RescueResource).filter(RescueResource.is_demo.is_(True)).count()
    if existing > 0:
        return
    demo_items = [
        ("NDRF Swift Water Rescue Team", "Rescue teams", 8, 8, "Guindy NDRF Rescue Base", 13.0067, 80.2206),
        ("Inflatable Flood Rescue Boat", "Boats", 10, 10, "Adyar Fire & Rescue Station", 13.0012, 80.2565),
        ("108 Emergency Trauma Ambulance", "Ambulances", 9, 9, "Guindy NDRF Rescue Base", 13.0067, 80.2206),
        ("Field Triage Medical Kit", "Medical kits", 80, 80, "Anna Nagar Emergency Depot", 13.0850, 80.2101),
        ("Ready-to-Eat Emergency Food Pack", "Food packets", 300, 300, "Anna Nagar Emergency Depot", 13.0850, 80.2101),
        ("Potable Drinking Water Pack (5L)", "Water packets", 400, 400, "Guindy NDRF Rescue Base", 13.0067, 80.2206),
        ("4x4 High-Clearance Rescue Truck", "Emergency vehicles", 6, 6, "Adyar Fire & Rescue Station", 13.0012, 80.2565),
    ]
    for name, cat, tot, avail, stn, lat, lon in demo_items:
        db.add(
            RescueResource(
                name=name,
                category=cat,
                total_quantity=tot,
                available_quantity=avail,
                station_name=stn,
                station_lat=lat,
                station_lon=lon,
                is_demo=True,
            )
        )
    db.commit()


async def load_chennai_demo_mission(db: Session) -> Mission:
    """Creates or returns the complete Chennai Flood Emergency Response demo mission."""
    existing = (
        db.query(Mission)
        .filter(Mission.is_demo.is_(True), Mission.mission_code == "DEMO-CHN-001")
        .first()
    )
    if existing:
        return existing

    assets = _ensure_demo_assets()
    _seed_demo_inventory(db)

    mission = Mission(
        mission_code="DEMO-CHN-001",
        name="CHENNAI FLOOD EMERGENCY RESPONSE",
        disaster_type="flood",
        location_name="Velachery & Adyar Basin, Chennai, India",
        latitude=12.9756,
        longitude=80.2207,
        description=(
            "SIMULATION MODE: Simulated monsoon inundation scenario across Velachery, Madipakkam, "
            "Kotturpuram, and T. Nagar South corridors using sample aerial change pairs and UAV feeds."
        ),
        status="created",
        is_demo=True,
        valid_building_count=42,
        incident_datetime=datetime.now(timezone.utc),
    )
    db.add(mission)
    db.commit()
    db.refresh(mission)

    mission_upload_dir = settings.UPLOAD_DIR / f"mission_{mission.id}"
    mission_upload_dir.mkdir(parents=True, exist_ok=True)

    role_specs = [
        ("before", assets["before"], "image", None, None, None, {}),
        ("after", assets["after"], "image", None, None, None, {}),
        (
            "drone_image",
            assets["drone_image"],
            "image",
            12.9756,
            80.2207,
            95.0,
            {"heading": 35.0, "pitch": -70.0, "roll": 0.0, "focal_length_mm": 24.0, "sensor_width_mm": 36.0},
        ),
        (
            "drone_video",
            assets["drone_video"],
            "video",
            12.9764,
            80.2215,
            90.0,
            {"heading": 40.0, "pitch": -75.0, "roll": 0.0, "focal_length_mm": 24.0, "sensor_width_mm": 36.0, "image_width": 640, "image_height": 480},
        ),
    ]

    for role, src_path, media_type, lat, lon, alt, cam_params in role_specs:
        dest = mission_upload_dir / src_path.name
        dest.write_bytes(src_path.read_bytes())
        exif_info = extract_exif_metadata(dest) if media_type == "image" else {}
        merged_cam = {**cam_params}
        if exif_info.get("image_width"):
            merged_cam["image_width"] = exif_info["image_width"]
        if exif_info.get("image_height"):
            merged_cam["image_height"] = exif_info["image_height"]

        db.add(
            UploadedFile(
                mission_id=mission.id,
                file_role=role,
                original_filename=src_path.name,
                stored_filename=f"demo_{mission.id}_{src_path.name}",
                media_type=media_type,
                file_size_bytes=dest.stat().st_size,
                file_path=str(dest),
                gps_lat=exif_info.get("gps_lat") or lat,
                gps_lon=exif_info.get("gps_lon") or lon,
                gps_alt=exif_info.get("gps_alt") or alt,
                exif_json=exif_info,
                camera_params_json=merged_cam,
                processed=False,
            )
        )

    # Simulated valid GIS building footprints in Velachery sector (clearly marked simulated)
    simulated_buildings = [
        ("residential_cluster_A", 12.9762, 80.2219),
        ("school_annex_velachery", 12.9798, 80.2191),
        ("substation_madipakkam", 12.9660, 80.1972),
    ]
    for label, blat, blon in simulated_buildings:
        db.add(
            GeospatialRecord(
                mission_id=mission.id,
                record_type="building",
                object_class=label,
                confidence=1.0,
                estimated_lat=blat,
                estimated_lon=blon,
                georef_status="georeferenced",
                uncertainty_meters=3.5,
                method="Simulated baseline GIS building input (Chennai demo)",
                is_simulated=True,
                metadata_json={"source": "SIMULATED_GIS_INPUT"},
            )
        )
    db.commit()

    # Execute the real 7-agent workflow on the demo assets
    await run_mission_workflow(mission.id, conf_threshold=0.25, frame_stride=5)
    db.refresh(mission)

    # Generate initial mission report bundle
    generate_mission_report_bundle(db, mission)
    db.refresh(mission)
    return mission
