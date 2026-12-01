from typing import Any, Dict, List


def classify_risk_level(score: float) -> str:
    if score <= 25.0:
        return "LOW"
    if score <= 50.0:
        return "MODERATE"
    if score <= 75.0:
        return "HIGH"
    return "CRITICAL"


def compute_zone_risk(
    zone_name: str,
    latitude: float | None,
    longitude: float | None,
    detected_people: int,
    damaged_buildings_input: int,
    flood_extent_pct: float,
    road_accessibility_score: float,
    nearest_hospital_km: float,
    nearest_shelter_km: float,
    available_resource_units: int,
    is_simulated: bool = False,
    extra_evidence: List[str] | None = None,
) -> Dict[str, Any]:
    """
    Transparent 0-100 decision-support risk prioritization calculation.
    Does not claim to be a validated real-world predictive hazard model.
    """
    people_pts = min(30.0, detected_people * 2.5)
    bldg_pts = min(20.0, damaged_buildings_input * 0.5)
    impact_pts = min(20.0, max(0.0, flood_extent_pct) * 0.5)
    road_pts = min(15.0, max(0.0, 1.0 - road_accessibility_score) * 15.0)
    proximity_pts = min(10.0, (nearest_hospital_km + nearest_shelter_km) * 1.1)
    resource_deficit = 5.0 if available_resource_units == 0 else (2.5 if available_resource_units < 10 else 0.0)

    total_score = round(
        min(100.0, people_pts + bldg_pts + impact_pts + road_pts + proximity_pts + resource_deficit),
        2,
    )
    level = classify_risk_level(total_score)

    factors = [
        {
            "factor": "Detected People",
            "contribution": round(people_pts, 2),
            "detail": f"{detected_people} person detection(s) observed in imagery/sector",
        },
        {
            "factor": "Valid Building Exposure",
            "contribution": round(bldg_pts, 2),
            "detail": f"{damaged_buildings_input} structure(s) from validated GIS/mission input",
        },
        {
            "factor": "Visual Impact / Flood Extent",
            "contribution": round(impact_pts, 2),
            "detail": f"{flood_extent_pct:.1f}% surface change / inundation estimate",
        },
        {
            "factor": "Road Accessibility Penalty",
            "contribution": round(road_pts, 2),
            "detail": f"Corridor accessibility ratio {road_accessibility_score:.2f} (1.0 = open)",
        },
        {
            "factor": "Facility Distance",
            "contribution": round(proximity_pts, 2),
            "detail": f"Hospital {nearest_hospital_km:.1f} km, Shelter {nearest_shelter_km:.1f} km",
        },
        {
            "factor": "Resource Availability Deficit",
            "contribution": round(resource_deficit, 2),
            "detail": f"{available_resource_units} available inventory units in staging pool",
        },
    ]

    evidence = [
        f"Composite heuristic score = {total_score:.1f}/100 ({level}).",
        f"People detected: {detected_people}; Valid building input count: {damaged_buildings_input}.",
        f"Estimated affected area / visual delta: {flood_extent_pct:.1f}%.",
    ]
    if extra_evidence:
        evidence.extend(extra_evidence)

    if level == "CRITICAL":
        recommendation = (
            "Immediate priority dispatch: deploy Swift Rescue Teams, Boats (if flooded), "
            "Ambulances, and Medical Kits pending operator approval; enforce detour routing."
        )
    elif level == "HIGH":
        recommendation = (
            "High priority response: stage Rescue Team + Ambulance and prepare evacuation shelter transfer."
        )
    elif level == "MODERATE":
        recommendation = (
            "Moderate watch: send reconnaissance unit, medical kits, and food/water relief packets."
        )
    else:
        recommendation = "Low immediate risk: continue aerial monitoring and maintain standby inventory."

    return {
        "zone_name": zone_name,
        "latitude": latitude,
        "longitude": longitude,
        "risk_score": total_score,
        "risk_level": level,
        "detected_people": detected_people,
        "damaged_buildings_input": damaged_buildings_input,
        "flood_extent_pct": round(flood_extent_pct, 2),
        "road_accessibility_score": round(road_accessibility_score, 3),
        "nearest_hospital_km": round(nearest_hospital_km, 2),
        "nearest_shelter_km": round(nearest_shelter_km, 2),
        "factors": factors,
        "evidence": evidence,
        "recommended_response": recommendation,
        "disclaimer": (
            "Decision-support index computed from current sensor, visual-change, and GIS inputs; "
            "not a validated real-world disaster forecast."
        ),
        "is_simulated": is_simulated,
    }
