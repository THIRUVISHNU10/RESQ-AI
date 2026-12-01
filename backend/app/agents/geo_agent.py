from typing import Any, Dict, List

from app.agents.base import AgentOutput, BaseAgent
from app.database.models import Detection, GeospatialRecord, Mission, UploadedFile
from app.database.session import SessionLocal
from app.geospatial.geo_engine import CameraParams, project_pixel_to_ground


class GeoIntelligenceAgent(BaseAgent):
    agent_name = "GeoIntelligenceAgent"
    stage_order = 3

    def _run(self, payload: Dict[str, Any], logs: List[str]) -> AgentOutput:
        mission_id = int(payload["mission_id"])
        override_cam = payload.get("camera_params") or {}

        db = SessionLocal()
        try:
            mission = db.query(Mission).filter(Mission.id == mission_id).first()
            if not mission:
                raise ValueError(f"Mission {mission_id} not found")

            detections = db.query(Detection).filter(Detection.mission_id == mission_id).all()
            files_map = {
                f.id: f
                for f in db.query(UploadedFile).filter(UploadedFile.mission_id == mission_id).all()
            }

            # Refresh projected detection geospatial records (preserve non-detection GIS features if any)
            db.query(GeospatialRecord).filter(
                GeospatialRecord.mission_id == mission_id,
                GeospatialRecord.record_type == "detection",
            ).delete()

            georef_cnt = 0
            approx_cnt = 0
            unref_cnt = 0
            missing_params_notes: List[str] = []

            # Deduplicate per frame/object or process up to 250 detections cleanly
            for det in detections[:250]:
                f = files_map.get(det.file_id)
                f_cam = (f.camera_params_json if f else {}) or {}
                f_exif = (f.exif_json if f else {}) or {}

                lat = override_cam.get("drone_lat") if override_cam.get("drone_lat") is not None else (f.gps_lat if f else None)
                lon = override_cam.get("drone_lon") if override_cam.get("drone_lon") is not None else (f.gps_lon if f else None)
                alt = override_cam.get("drone_alt") if override_cam.get("drone_alt") is not None else (f.gps_alt if f else None)

                heading = float(override_cam.get("heading") if override_cam.get("heading") is not None else f_cam.get("heading", 0.0))
                pitch = float(override_cam.get("pitch") if override_cam.get("pitch") is not None else f_cam.get("pitch", -90.0))
                roll = float(override_cam.get("roll") if override_cam.get("roll") is not None else f_cam.get("roll", 0.0))
                focal = float(override_cam.get("focal_length_mm") if override_cam.get("focal_length_mm") is not None else f_cam.get("focal_length_mm", 24.0))
                sensor_w = float(override_cam.get("sensor_width_mm") if override_cam.get("sensor_width_mm") is not None else f_cam.get("sensor_width_mm", 36.0))
                img_w = int(f_cam.get("image_width") or f_exif.get("image_width") or 1280)
                img_h = int(f_cam.get("image_height") or f_exif.get("image_height") or 720)

                cx = (det.bbox_x1 + det.bbox_x2) / 2.0
                cy = (det.bbox_y1 + det.bbox_y2) / 2.0

                params = CameraParams(
                    drone_lat=lat,
                    drone_lon=lon,
                    drone_alt=alt,
                    heading=heading,
                    pitch=pitch,
                    roll=roll,
                    focal_length_mm=focal,
                    sensor_width_mm=sensor_w,
                    image_width=img_w,
                    image_height=img_h,
                )

                est_lat, est_lon, g_status, uncertainty_m, method_note = project_pixel_to_ground(
                    cx, cy, params
                )
                if g_status == "georeferenced":
                    georef_cnt += 1
                elif g_status == "approximate":
                    approx_cnt += 1
                else:
                    unref_cnt += 1
                    if method_note not in missing_params_notes:
                        missing_params_notes.append(method_note)

                db.add(
                    GeospatialRecord(
                        mission_id=mission_id,
                        detection_id=det.id,
                        file_id=det.file_id,
                        record_type="detection",
                        object_class=det.class_name,
                        confidence=det.confidence,
                        pixel_x=round(cx, 1),
                        pixel_y=round(cy, 1),
                        estimated_lat=est_lat,
                        estimated_lon=est_lon,
                        georef_status=g_status,
                        uncertainty_meters=uncertainty_m,
                        method=method_note,
                        is_simulated=mission.is_demo,
                        metadata_json={
                            "drone_lat": lat,
                            "drone_lon": lon,
                            "drone_alt": alt,
                            "heading": heading,
                            "pitch": pitch,
                        },
                    )
                )

            db.commit()

            findings = [
                f"Processed {min(len(detections), 250)} detection record(s) for ground georeferencing.",
                f"Georeferenced: {georef_cnt}, Approximate: {approx_cnt}, Unreferenced: {unref_cnt}.",
            ]
            evidence = [
                "Coordinate projection uses pinhole camera ray-ground intersection transformed from local AEQD to WGS84.",
                "Detections lacking valid EXIF/manual GPS or altitude are never assigned fabricated coordinates.",
            ] + missing_params_notes

            recs = []
            if unref_cnt > 0 or approx_cnt > 0:
                recs.append(
                    "Supply drone GPS (lat, lon), AGL altitude, and camera pitch/focal length to upgrade unreferenced/approximate records."
                )
            else:
                recs.append("Geospatial coordinates exported and ready for RiskAnalysisAgent & Leaflet display.")

            logs.append(
                f"Georeferencing summary -> georeferenced={georef_cnt}, approximate={approx_cnt}, unreferenced={unref_cnt}."
            )

            return AgentOutput(
                agent_name=self.agent_name,
                stage_order=self.stage_order,
                status="completed",
                input_summary={
                    "mission_id": mission_id,
                    "detections_evaluated": min(len(detections), 250),
                },
                output_summary={
                    "georeferenced_count": georef_cnt,
                    "approximate_count": approx_cnt,
                    "unreferenced_count": unref_cnt,
                },
                findings=findings,
                evidence=evidence,
                recommendations=recs,
                logs=logs,
            )
        finally:
            db.close()
