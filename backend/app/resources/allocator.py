from typing import List

from sqlalchemy.orm import Session

from app.database.models import Mission, RescueResource, ResourceDeployment, RiskAssessment


def generate_allocation_recommendations(
    db: Session,
    mission: Mission,
    risks: List[RiskAssessment],
) -> List[ResourceDeployment]:
    """
    Allocates rescue inventory strictly within available_quantity across priority zones
    (CRITICAL -> HIGH -> MODERATE -> LOW). All recommendations remain 'pending_approval'
    until an operator approves or rejects them.
    """
    # Clear old unapproved proposals for this mission before generating fresh plan
    db.query(ResourceDeployment).filter(
        ResourceDeployment.mission_id == mission.id,
        ResourceDeployment.status == "pending_approval",
    ).delete()
    db.commit()

    resources = db.query(RescueResource).filter(RescueResource.available_quantity > 0).all()
    remaining = {r.id: r.available_quantity for r in resources}

    sorted_risks = sorted(risks, key=lambda r: r.risk_score, reverse=True)
    created: List[ResourceDeployment] = []

    def allocate_category(
        risk: RiskAssessment,
        category: str,
        desired_qty: int,
        reason: str,
    ):
        if desired_qty <= 0:
            return
        candidates = [r for r in resources if r.category == category and remaining.get(r.id, 0) > 0]
        needed = desired_qty
        for res in candidates:
            avail = remaining[res.id]
            take = min(avail, needed)
            if take <= 0:
                continue
            remaining[res.id] -= take
            needed -= take
            dep = ResourceDeployment(
                mission_id=mission.id,
                risk_assessment_id=risk.id,
                zone_name=risk.zone_name,
                resource_id=res.id,
                resource_name=res.name,
                resource_category=res.category,
                quantity_recommended=take,
                status="pending_approval",
                rationale=reason,
            )
            db.add(dep)
            created.append(dep)
            if needed <= 0:
                break

    for risk in sorted_risks:
        lvl = risk.risk_level.upper()
        people = max(1, risk.detected_people)
        if lvl == "CRITICAL":
            teams = 2
            ambulances = 2
            boats = 2 if (mission.disaster_type == "flood" or risk.flood_extent_pct >= 12.0) else 0
            med_kits = min(15, max(4, people * 2))
            food_pkts = min(40, max(10, people * 4))
            water_pkts = min(50, max(12, people * 5))
        elif lvl == "HIGH":
            teams = 1
            ambulances = 1
            boats = 1 if (mission.disaster_type == "flood" or risk.flood_extent_pct >= 15.0) else 0
            med_kits = min(10, max(3, people))
            food_pkts = min(25, max(6, people * 2))
            water_pkts = min(30, max(8, people * 3))
        elif lvl == "MODERATE":
            teams = 1
            ambulances = 0
            boats = 0
            med_kits = 2
            food_pkts = 8
            water_pkts = 10
        else:
            teams = 0
            ambulances = 0
            boats = 0
            med_kits = 1
            food_pkts = 4
            water_pkts = 5

        base_why = f"Zone '{risk.zone_name}' scored {risk.risk_score:.1f}/100 ({lvl}) with {risk.detected_people} detected person(s) and {risk.flood_extent_pct:.1f}% impact."
        allocate_category(risk, "Rescue teams", teams, f"Rescue deployment recommended: {base_why}")
        allocate_category(risk, "Ambulances", ambulances, f"Medical evacuation support: {base_why}")
        allocate_category(risk, "Boats", boats, f"Water rescue capability required due to flood impact: {base_why}")
        allocate_category(risk, "Medical kits", med_kits, f"Field triage kits scaled to priority & detected population: {base_why}")
        allocate_category(risk, "Food packets", food_pkts, f"Emergency nutrition rations: {base_why}")
        allocate_category(risk, "Water packets", water_pkts, f"Potable water supply: {base_why}")

    db.commit()
    for dep in created:
        db.refresh(dep)
    return created
