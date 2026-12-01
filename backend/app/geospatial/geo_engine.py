import csv
import io
import json
import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from geopy.distance import geodesic
from pyproj import Transformer
from shapely.geometry import Point, mapping


@dataclass
class CameraParams:
    drone_lat: Optional[float]
    drone_lon: Optional[float]
    drone_alt: Optional[float]
    heading: float = 0.0
    pitch: float = -90.0
    roll: float = 0.0
    focal_length_mm: float = 24.0
    sensor_width_mm: float = 36.0
    image_width: int = 1280
    image_height: int = 720
    intrinsic_matrix: Optional[List[List[float]]] = None


def build_intrinsic_matrix(params: CameraParams) -> np.ndarray:
    if params.intrinsic_matrix is not None:
        return np.array(params.intrinsic_matrix, dtype=np.float64)
    fx = (params.focal_length_mm / params.sensor_width_mm) * float(params.image_width)
    fy = fx
    cx = float(params.image_width) / 2.0
    cy = float(params.image_height) / 2.0
    return np.array([[fx, 0.0, cx], [0.0, fy, cy], [0.0, 0.0, 1.0]], dtype=np.float64)


def _rot_x(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float64)


def _rot_z(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)


def _rot_roll_optical(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)


def project_pixel_to_ground(
    pixel_x: float,
    pixel_y: float,
    params: CameraParams,
) -> Tuple[Optional[float], Optional[float], str, Optional[float], str]:
    """
    Projects image pixel (u, v) onto ground plane (z=0) using pinhole camera
    ray-ground intersection and local AEQD -> WGS84 projection.

    Returns:
        (estimated_lat, estimated_lon, georef_status, uncertainty_meters, method_note)
    """
    if params.drone_lat is None or params.drone_lon is None:
        return (
            None,
            None,
            "unreferenced",
            None,
            "Missing drone GPS latitude/longitude; coordinates not fabricated.",
        )

    if params.drone_alt is None or params.drone_alt <= 0:
        return (
            round(params.drone_lat, 7),
            round(params.drone_lon, 7),
            "approximate",
            max(35.0, 0.0),
            "Drone GPS available without valid AGL altitude; marked approximate at platform nadir.",
        )

    if not params.focal_length_mm or not params.sensor_width_mm or params.image_width <= 0:
        return (
            round(params.drone_lat, 7),
            round(params.drone_lon, 7),
            "approximate",
            max(25.0, params.drone_alt * 0.35),
            "Missing camera focal/sensor calibration; marked approximate at platform position.",
        )

    K = build_intrinsic_matrix(params)
    K_inv = np.linalg.inv(K)
    ray_cam = K_inv @ np.array([pixel_x, pixel_y, 1.0], dtype=np.float64)

    # Apply camera roll around optical Z axis
    ray_cam_rolled = _rot_roll_optical(params.roll) @ ray_cam

    # Map base horizontal North-facing camera frame (X=Right/East, Y=Down, Z=Forward/North)
    # into local ENU frame (East, North, Up)
    ray_enu_base = np.array(
        [ray_cam_rolled[0], ray_cam_rolled[2], -ray_cam_rolled[1]],
        dtype=np.float64,
    )

    # Apply camera pitch around East axis (-90 deg = nadir straight down)
    ray_pitched = _rot_x(params.pitch) @ ray_enu_base

    # Apply clockwise heading around Up axis
    ray_world = _rot_z(-params.heading) @ ray_pitched

    # Intersect with flat ground plane U = 0 from camera height U = drone_alt
    if ray_world[2] >= -1e-3:
        return (
            None,
            None,
            "unreferenced",
            None,
            "Camera ray points at or above horizon; ground intersection undefined.",
        )

    t = -params.drone_alt / ray_world[2]
    east_m = float(t * ray_world[0])
    north_m = float(t * ray_world[1])

    # Guard against extreme oblique projections > 3 km
    ground_range = math.hypot(east_m, north_m)
    if ground_range > 3000.0:
        return (
            None,
            None,
            "unreferenced",
            None,
            f"Oblique ground projection distance ({ground_range:.0f}m) exceeds reliable threshold.",
        )

    proj_aeqd = f"+proj=aeqd +lat_0={params.drone_lat} +lon_0={params.drone_lon} +datum=WGS84 +units=m +no_defs"
    transformer = Transformer.from_crs(proj_aeqd, "EPSG:4326", always_xy=True)
    est_lon, est_lat = transformer.transform(east_m, north_m)

    # Positional uncertainty estimate: base GNSS (~2.5m) + altitude/obliquity propagation
    nadir_off_deg = abs(90.0 + params.pitch)
    uncertainty = 2.5 + 0.02 * params.drone_alt + 0.12 * nadir_off_deg + 0.015 * ground_range
    return (
        round(float(est_lat), 7),
        round(float(est_lon), 7),
        "georeferenced",
        round(float(uncertainty), 2),
        "Pinhole camera ray-ground intersection (AEQD->WGS84)",
    )


def evaluate_georeferencing_accuracy(
    params: CameraParams,
    samples: List[Dict[str, Any]],
    target_meters: float = 10.0,
) -> Dict[str, Any]:
    """Evaluates estimated ground coordinates against ground-truth control points."""
    results: List[Dict[str, Any]] = []
    errors: List[float] = []

    for s in samples:
        est_lat, est_lon, status, _, _ = project_pixel_to_ground(
            float(s["pixel_x"]), float(s["pixel_y"]), params
        )
        gt_lat = float(s["ground_truth_lat"])
        gt_lon = float(s["ground_truth_lon"])
        if est_lat is None or est_lon is None:
            err_m = 9999.0
        else:
            err_m = float(geodesic((est_lat, est_lon), (gt_lat, gt_lon)).meters)

        errors.append(err_m)
        results.append(
            {
                "id": s["id"],
                "label": s["label"],
                "pixel_x": float(s["pixel_x"]),
                "pixel_y": float(s["pixel_y"]),
                "estimated_lat": est_lat if est_lat is not None else 0.0,
                "estimated_lon": est_lon if est_lon is not None else 0.0,
                "ground_truth_lat": gt_lat,
                "ground_truth_lon": gt_lon,
                "error_meters": round(err_m, 3),
                "status": status,
            }
        )

    mean_err = sum(errors) / len(errors) if errors else 0.0
    max_err = max(errors) if errors else 0.0
    min_err = min(errors) if errors else 0.0
    target_met = bool(errors) and mean_err <= target_meters

    summary = (
        f"Evaluated {len(results)} control points: mean error = {mean_err:.2f} m, "
        f"max error = {max_err:.2f} m. Target <= {target_meters:.1f} m: "
        f"{'PASSED' if target_met else 'NOT MET'}."
    )

    return {
        "sample_count": len(results),
        "mean_error_meters": round(mean_err, 3),
        "max_error_meters": round(max_err, 3),
        "min_error_meters": round(min_err, 3),
        "target_meters": target_meters,
        "target_met": target_met,
        "summary": summary,
        "results": results,
    }


def records_to_geojson(records: List[Any]) -> Dict[str, Any]:
    features = []
    for rec in records:
        if rec.estimated_lat is None or rec.estimated_lon is None:
            continue
        geom = mapping(Point(float(rec.estimated_lon), float(rec.estimated_lat)))
        features.append(
            {
                "type": "Feature",
                "geometry": geom,
                "properties": {
                    "id": rec.id,
                    "mission_id": rec.mission_id,
                    "record_type": rec.record_type,
                    "object_class": rec.object_class,
                    "confidence": rec.confidence,
                    "georef_status": rec.georef_status,
                    "uncertainty_meters": rec.uncertainty_meters,
                    "method": rec.method,
                    "is_simulated": rec.is_simulated,
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}


def records_to_csv_string(records: List[Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "mission_id",
            "record_type",
            "object_class",
            "confidence",
            "pixel_x",
            "pixel_y",
            "estimated_lat",
            "estimated_lon",
            "georef_status",
            "uncertainty_meters",
            "method",
            "is_simulated",
        ]
    )
    for rec in records:
        writer.writerow(
            [
                rec.id,
                rec.mission_id,
                rec.record_type,
                rec.object_class,
                rec.confidence,
                rec.pixel_x,
                rec.pixel_y,
                rec.estimated_lat,
                rec.estimated_lon,
                rec.georef_status,
                rec.uncertainty_meters,
                rec.method,
                rec.is_simulated,
            ]
        )
    return buf.getvalue()
