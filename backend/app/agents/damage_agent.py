from pathlib import Path
from typing import Any, Dict, List

from app.agents.base import AgentOutput, BaseAgent
from app.config import settings
from app.damage.comparator import compare_before_after_images
from app.database.models import DamageAssessment, UploadedFile
from app.database.session import SessionLocal


class DamageAssessmentAgent(BaseAgent):
    agent_name = "DamageAssessmentAgent"
    stage_order = 2

    def _run(self, payload: Dict[str, Any], logs: List[str]) -> AgentOutput:
        mission_id = int(payload["mission_id"])
        db = SessionLocal()
        try:
            before_file = (
                db.query(UploadedFile)
                .filter(
                    UploadedFile.mission_id == mission_id,
                    UploadedFile.file_role == "before",
                    UploadedFile.media_type == "image",
                )
                .order_by(UploadedFile.created_at.desc())
                .first()
            )
            after_file = (
                db.query(UploadedFile)
                .filter(
                    UploadedFile.mission_id == mission_id,
                    UploadedFile.file_role == "after",
                    UploadedFile.media_type == "image",
                )
                .order_by(UploadedFile.created_at.desc())
                .first()
            )

            if not before_file or not after_file:
                return AgentOutput(
                    agent_name=self.agent_name,
                    stage_order=self.stage_order,
                    status="skipped",
                    input_summary={
                        "mission_id": mission_id,
                        "has_before": bool(before_file),
                        "has_after": bool(after_file),
                    },
                    output_summary={},
                    findings=["Before/after image pair incomplete; visual change assessment skipped."],
                    evidence=["Both 'before' and 'after' role images are required for temporal comparison."],
                    recommendations=["Upload both a before-disaster and after-disaster image to assess visual change."],
                    logs=logs + ["Skipped: missing before or after image pair."],
                )

            out_dir = settings.OUTPUT_DIR / f"mission_{mission_id}" / "damage"
            diff_path = out_dir / f"diff_{before_file.id}_{after_file.id}.png"
            overlay_path = out_dir / f"overlay_{before_file.id}_{after_file.id}.png"

            logs.append(
                f"Comparing baseline '{before_file.original_filename}' vs post-event '{after_file.original_filename}'."
            )
            res = compare_before_after_images(
                Path(before_file.file_path),
                Path(after_file.file_path),
                diff_path,
                overlay_path,
            )

            assessment = DamageAssessment(
                mission_id=mission_id,
                before_file_id=before_file.id,
                after_file_id=after_file.id,
                alignment_method=res["alignment_method"],
                alignment_score=res["alignment_score"],
                change_percentage=res["change_percentage"],
                ssim_score=res["ssim_score"],
                concern_level=res["concern_level"],
                affected_regions_json=res["affected_regions"],
                evidence_json=res["evidence"],
                diff_image_path=res["diff_image_path"],
                overlay_image_path=res["overlay_image_path"],
                methodology_note=res["methodology_note"],
                disclaimer=res["disclaimer"],
            )
            db.add(assessment)
            db.commit()
            db.refresh(assessment)

            return AgentOutput(
                agent_name=self.agent_name,
                stage_order=self.stage_order,
                status="completed",
                input_summary={
                    "before_file": before_file.original_filename,
                    "after_file": after_file.original_filename,
                },
                output_summary={
                    "assessment_id": assessment.id,
                    "change_percentage": res["change_percentage"],
                    "ssim_score": res["ssim_score"],
                    "concern_level": res["concern_level"],
                    "regions_count": len(res["affected_regions"]),
                },
                findings=[
                    f"Temporal change assessment classified as '{res['concern_level']}' ({res['change_percentage']:.2f}% changed pixels).",
                    f"Detected {len(res['affected_regions'])} clustered anomaly region(s).",
                ],
                evidence=res["evidence"] + [res["disclaimer"]],
                recommendations=[
                    "Inspect highlighted regions visually and combine with valid GIS building footprints before confirming structural damage."
                ],
                logs=logs,
            )
        finally:
            db.close()
