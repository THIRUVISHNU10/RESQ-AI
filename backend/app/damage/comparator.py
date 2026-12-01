from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np


def _compute_ssim_map(gray1: np.ndarray, gray2: np.ndarray) -> tuple[float, np.ndarray]:
    """Computes local SSIM score & map using fast OpenCV Gaussian windows."""
    g1 = gray1.astype(np.float64)
    g2 = gray2.astype(np.float64)

    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2

    mu1 = cv2.GaussianBlur(g1, (11, 11), 1.5)
    mu2 = cv2.GaussianBlur(g2, (11, 11), 1.5)

    mu1_sq = mu1 * mu1
    mu2_sq = mu2 * mu2
    mu1_mu2 = mu1 * mu2

    sigma1_sq = cv2.GaussianBlur(g1 * g1, (11, 11), 1.5) - mu1_sq
    sigma2_sq = cv2.GaussianBlur(g2 * g2, (11, 11), 1.5) - mu2_sq
    sigma12 = cv2.GaussianBlur(g1 * g2, (11, 11), 1.5) - mu1_mu2

    num = (2.0 * mu1_mu2 + c1) * (2.0 * sigma12 + c2)
    den = (mu1_sq + mu2_sq + c1) * (sigma1_sq + sigma2_sq + c2)
    ssim_map = num / np.maximum(den, 1e-8)
    return float(np.mean(ssim_map)), np.clip(ssim_map, -1.0, 1.0)


def compare_before_after_images(
    before_path: Path,
    after_path: Path,
    diff_output_path: Path,
    overlay_output_path: Path,
) -> Dict[str, Any]:
    """
    Aligns before/after imagery via ORB+Homography (with spatial resize fallback),
    computes SSIM and intensity change maps, highlights changed regions, and emits
    evidence-backed concern classifications.
    """
    before_img = cv2.imread(str(before_path))
    after_img = cv2.imread(str(after_path))
    if before_img is None or after_img is None:
        raise ValueError("Unable to read before or after disaster image.")

    h_ref, w_ref = before_img.shape[:2]
    # Limit working resolution to protect 16 GB RAM CPU runtime
    max_dim = 1024
    if max(h_ref, w_ref) > max_dim:
        scale = max_dim / float(max(h_ref, w_ref))
        before_img = cv2.resize(
            before_img, (int(w_ref * scale), int(h_ref * scale)), interpolation=cv2.INTER_AREA
        )
        h_ref, w_ref = before_img.shape[:2]

    after_resized = cv2.resize(after_img, (w_ref, h_ref), interpolation=cv2.INTER_AREA)
    gray_before = cv2.cvtColor(before_img, cv2.COLOR_BGR2GRAY)
    gray_after = cv2.cvtColor(after_resized, cv2.COLOR_BGR2GRAY)

    alignment_method = "resized_direct"
    alignment_score = 0.0
    aligned_after = after_resized

    # Attempt ORB feature registration
    try:
        orb = cv2.ORB_create(nfeatures=1000)
        kp1, des1 = orb.detectAndCompute(gray_before, None)
        kp2, des2 = orb.detectAndCompute(gray_after, None)
        if des1 is not None and des2 is not None and len(kp1) >= 15 and len(kp2) >= 15:
            matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
            matches = sorted(matcher.match(des1, des2), key=lambda m: m.distance)
            good = [m for m in matches[:80] if m.distance < 48]
            if len(good) >= 14:
                pts_before = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
                pts_after = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
                H, mask = cv2.findHomography(pts_after, pts_before, cv2.RANSAC, 5.0)
                if H is not None and mask is not None:
                    inliers = int(mask.sum())
                    det = float(np.linalg.det(H[:2, :2]))
                    if inliers >= 12 and 0.6 <= abs(det) <= 1.6:
                        aligned_after = cv2.warpPerspective(after_resized, H, (w_ref, h_ref))
                        alignment_method = "orb_homography"
                        alignment_score = round(inliers / float(len(good)), 3)
    except Exception:
        alignment_method = "resized_direct"

    gray_aligned = cv2.cvtColor(aligned_after, cv2.COLOR_BGR2GRAY)
    ssim_score, ssim_map = _compute_ssim_map(gray_before, gray_aligned)

    # Combined perceptual RGB/intensity change + SSIM structural dissimilarity
    abs_diff = cv2.absdiff(before_img, aligned_after).astype(np.float64) / 255.0
    mean_rgb_diff = np.mean(abs_diff, axis=2)
    max_rgb_diff = np.max(abs_diff, axis=2)
    color_delta = np.maximum(mean_rgb_diff, max_rgb_diff * 0.85)
    ssim_dissim = np.clip((1.0 - ssim_map) / 2.0, 0.0, 1.0)
    combined_delta = np.clip(
        np.maximum(color_delta, 0.55 * color_delta + 0.45 * ssim_dissim), 0.0, 1.0
    )

    # Binary mask of significant visual changes
    change_mask = (combined_delta > 0.14).astype(np.uint8) * 255
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    change_mask = cv2.morphologyEx(change_mask, cv2.MORPH_OPEN, kernel)
    change_mask = cv2.morphologyEx(change_mask, cv2.MORPH_CLOSE, kernel)

    total_pixels = float(w_ref * h_ref)
    changed_pixels = float(np.count_nonzero(change_mask))
    change_percentage = round((changed_pixels / total_pixels) * 100.0, 2)

    # Generate difference heatmap
    heatmap_uint8 = np.uint8(np.clip(combined_delta * 255.0, 0, 255))
    diff_heatmap = cv2.applyColorMap(heatmap_uint8, cv2.COLORMAP_INFERNO)
    diff_output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(diff_output_path), diff_heatmap)

    # Contour extraction for affected regions
    contours, _ = cv2.findContours(change_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    regions: List[Dict[str, Any]] = []
    overlay = aligned_after.copy()

    tint = overlay.copy()
    tint[change_mask > 0] = (40, 60, 240)
    overlay = cv2.addWeighted(overlay, 0.65, tint, 0.35, 0)

    min_area = max(120.0, total_pixels * 0.001)
    idx = 1
    for cnt in sorted(contours, key=cv2.contourArea, reverse=True):
        area = float(cv2.contourArea(cnt))
        if area < min_area:
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        region_delta = float(np.mean(combined_delta[y : y + bh, x : x + bw]))
        regions.append(
            {
                "id": idx,
                "bbox": [int(x), int(y), int(x + bw), int(y + bh)],
                "area_px": int(round(area)),
                "area_pct": round((area / total_pixels) * 100.0, 2),
                "mean_intensity_delta": round(region_delta, 3),
            }
        )
        cv2.rectangle(overlay, (x, y), (x + bw, y + bh), (0, 216, 255), 2)
        cv2.putText(
            overlay,
            f"CHG-{idx}",
            (x + 3, max(16, y - 5)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 216, 255),
            1,
            cv2.LINE_AA,
        )
        idx += 1
        if idx > 25:
            break

    overlay_output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(overlay_output_path), overlay)

    if change_percentage < 5.0:
        concern_level = "Low concern"
    elif change_percentage < 15.0:
        concern_level = "Moderate concern"
    elif change_percentage < 35.0:
        concern_level = "High concern"
    else:
        concern_level = "Critical concern"

    evidence = [
        f"Visual change mask covers {change_percentage:.2f}% of aligned scene ({int(changed_pixels)}/{int(total_pixels)} pixels).",
        f"Mean Structural Similarity Index (SSIM) between baseline and post-event view: {ssim_score:.3f}.",
        f"Identified {len(regions)} contiguous changed region(s) exceeding delta threshold (>0.14 normalized score).",
        f"Image alignment method used: {alignment_method} (consensus score: {alignment_score}).",
    ]

    return {
        "alignment_method": alignment_method,
        "alignment_score": alignment_score,
        "change_percentage": change_percentage,
        "ssim_score": round(ssim_score, 4),
        "concern_level": concern_level,
        "affected_regions": regions,
        "evidence": evidence,
        "diff_image_path": str(diff_output_path),
        "overlay_image_path": str(overlay_output_path),
        "methodology_note": (
            "Computed via OpenCV ORB/Homography alignment (with resize fallback), Gaussian SSIM "
            "dissimilarity, RGB intensity delta, and morphological region clustering."
        ),
        "disclaimer": (
            "Pixel and structural-similarity changes indicate visual anomalies such as surface inundation, "
            "debris, or lighting shifts; visual differences alone do not confirm structural engineering damage."
        ),
    }
