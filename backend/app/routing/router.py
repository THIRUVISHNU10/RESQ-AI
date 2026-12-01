import heapq
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from geopy.distance import geodesic

DATASET_PATH = Path(__file__).resolve().parent.parent.parent.parent / "datasets" / "chennai_road_network.json"


def load_road_network(center_lat: Optional[float] = None, center_lon: Optional[float] = None) -> Dict[str, Any]:
    """
    Loads the Chennai OSM-derived road graph. If a custom mission is located outside
    Chennai, synthesizes a local provisional corridor network around the mission centroid
    and labels it explicitly as synthetic/provisional.
    """
    with open(DATASET_PATH, "r", encoding="utf-8") as fh:
        base = json.load(fh)

    use_chennai = True
    if center_lat is not None and center_lon is not None:
        dist_from_chennai = geodesic((center_lat, center_lon), (13.0418, 80.2341)).kilometers
        if dist_from_chennai > 80.0:
            use_chennai = False

    if not use_chennai and center_lat is not None and center_lon is not None:
        # Build local provisional radial/grid network around mission coordinates
        d = 0.018
        nodes = [
            {"id": "STN_LOCAL", "name": "Local Command Staging Base", "type": "rescue_station", "lat": center_lat - d, "lon": center_lon - d},
            {"id": "HOSP_LOCAL", "name": "Regional Referral Hospital", "type": "hospital", "lat": center_lat + d, "lon": center_lon - d},
            {"id": "SHL_LOCAL", "name": "Emergency Relief Shelter", "type": "shelter", "lat": center_lat + d, "lon": center_lon + d},
            {"id": "ZONE_PRIMARY", "name": "Primary Affected Sector", "type": "affected_zone", "lat": center_lat, "lon": center_lon},
            {"id": "JCT_NORTH", "name": "North Bypass Junction", "type": "junction", "lat": center_lat + d * 0.5, "lon": center_lon},
            {"id": "JCT_EAST", "name": "East Arterial Junction", "type": "junction", "lat": center_lat, "lon": center_lon + d},
        ]
        segments = [
            {"id": "LSEG_1", "name": "South-West Arterial Approach", "from_node": "STN_LOCAL", "to_node": "ZONE_PRIMARY", "status": "open", "verified": False},
            {"id": "LSEG_2", "name": "West Bypass Corridor", "from_node": "STN_LOCAL", "to_node": "HOSP_LOCAL", "status": "open", "verified": False},
            {"id": "LSEG_3", "name": "North Hospital Link", "from_node": "HOSP_LOCAL", "to_node": "JCT_NORTH", "status": "open", "verified": False},
            {"id": "LSEG_4", "name": "North-Center Link", "from_node": "JCT_NORTH", "to_node": "ZONE_PRIMARY", "status": "open", "verified": False},
            {"id": "LSEG_5", "name": "East Detour Corridor", "from_node": "ZONE_PRIMARY", "to_node": "JCT_EAST", "status": "open", "verified": False},
            {"id": "LSEG_6", "name": "Shelter Access Road", "from_node": "JCT_EAST", "to_node": "SHL_LOCAL", "status": "open", "verified": False},
            {"id": "LSEG_7", "name": "North-East Relief Loop", "from_node": "JCT_NORTH", "to_node": "SHL_LOCAL", "status": "open", "verified": False},
        ]
        base = {
            "metadata": {
                "source": "Mission-centered provisional corridor network (live OSM feed unavailable)",
                "is_live_verified": False,
            },
            "nodes": nodes,
            "segments": segments,
        }

    node_map = {n["id"]: n for n in base["nodes"]}
    enriched_segments = []
    for seg in base["segments"]:
        n1 = node_map[seg["from_node"]]
        n2 = node_map[seg["to_node"]]
        dist_km = round(float(geodesic((n1["lat"], n1["lon"]), (n2["lat"], n2["lon"])).kilometers), 3)
        enriched_segments.append(
            {
                **seg,
                "distance_km": dist_km,
                "coordinates": [[n1["lat"], n1["lon"]], [n2["lat"], n2["lon"]]],
            }
        )

    return {
        "metadata": base["metadata"],
        "nodes": base["nodes"],
        "node_map": node_map,
        "segments": enriched_segments,
    }


def _shortest_path(
    node_map: Dict[str, Any],
    segments: List[Dict[str, Any]],
    start_id: str,
    goal_id: str,
    algorithm: str = "dijkstra",
    excluded_ids: Set[str] | None = None,
    penalized_ids: Set[str] | None = None,
) -> Optional[Tuple[List[str], List[Dict[str, Any]], float]]:
    excluded = excluded_ids or set()
    penalized = penalized_ids or set()
    adj: Dict[str, List[Tuple[str, Dict[str, Any], float]]] = {nid: [] for nid in node_map}

    for seg in segments:
        if seg["id"] in excluded or seg["status"] in {"blocked", "flooded"}:
            continue
        weight = float(seg["distance_km"])
        if seg["id"] in penalized:
            weight *= 5.0
        adj[seg["from_node"]].append((seg["to_node"], seg, weight))
        adj[seg["to_node"]].append((seg["from_node"], seg, weight))

    def heuristic(nid: str) -> float:
        if algorithm != "astar":
            return 0.0
        n1, n2 = node_map[nid], node_map[goal_id]
        return float(geodesic((n1["lat"], n1["lon"]), (n2["lat"], n2["lon"])).kilometers)

    pq: List[Tuple[float, float, str]] = [(heuristic(start_id), 0.0, start_id)]
    best_g: Dict[str, float] = {start_id: 0.0}
    parent: Dict[str, Tuple[str, Dict[str, Any]]] = {}

    while pq:
        _, g_curr, curr = heapq.heappop(pq)
        if curr == goal_id:
            # Reconstruct
            nodes_path = [goal_id]
            segs_used: List[Dict[str, Any]] = []
            cur_n = goal_id
            while cur_n in parent:
                prev_n, seg = parent[cur_n]
                nodes_path.append(prev_n)
                segs_used.append(seg)
                cur_n = prev_n
            nodes_path.reverse()
            segs_used.reverse()
            true_dist = round(sum(float(s["distance_km"]) for s in segs_used), 3)
            return nodes_path, segs_used, true_dist

        if g_curr > best_g.get(curr, float("inf")):
            continue

        for nxt, seg, w in adj.get(curr, []):
            cand_g = g_curr + w
            if cand_g < best_g.get(nxt, float("inf")):
                best_g[nxt] = cand_g
                parent[nxt] = (curr, seg)
                heapq.heappush(pq, (cand_g + heuristic(nxt), cand_g, nxt))

    return None


def compute_emergency_routes(
    mission_id: int,
    station_id: str,
    destination_id: str,
    algorithm: str = "dijkstra",
    blocked_segment_ids: List[str] | None = None,
    flooded_segment_ids: List[str] | None = None,
    center_lat: Optional[float] = None,
    center_lon: Optional[float] = None,
) -> Dict[str, Any]:
    net = load_road_network(center_lat, center_lon)
    node_map = net["node_map"]
    segments = net["segments"]

    if station_id not in node_map or destination_id not in node_map:
        raise ValueError("Invalid station_id or destination_id for road network.")

    blocked_set = set(blocked_segment_ids or [])
    flooded_set = set(flooded_segment_ids or [])

    updated_segments = []
    for seg in segments:
        status = seg["status"]
        if seg["id"] in blocked_set:
            status = "blocked"
        elif seg["id"] in flooded_set:
            status = "flooded"
        elif blocked_segment_ids is not None or flooded_segment_ids is not None:
            # If user explicitly passed lists, allow clearing previously marked defaults
            if seg["id"] not in blocked_set and seg["id"] not in flooded_set and status in {"blocked", "flooded"}:
                status = "open"
        updated_segments.append({**seg, "status": status})

    excluded_segments = [s for s in updated_segments if s["status"] in {"blocked", "flooded"}]
    station = node_map[station_id]
    dest = node_map[destination_id]

    primary = _shortest_path(node_map, updated_segments, station_id, destination_id, algorithm=algorithm)

    def format_route(res: Optional[Tuple[List[str], List[Dict[str, Any]], float]], label: str) -> Dict[str, Any]:
        if not res:
            return {
                "found": False,
                "algorithm": algorithm,
                "station_name": station["name"],
                "destination_name": dest["name"],
                "total_distance_km": 0.0,
                "estimated_time_min": 0.0,
                "is_provisional": True,
                "condition_status": "PROVISIONAL — No accessible route",
                "node_path": [],
                "coordinates": [],
                "segments_used": [],
                "excluded_segments": excluded_segments,
                "notes": [f"No open path found for {label} after excluding {len(excluded_segments)} inaccessible segment(s)."],
            }
        node_ids, segs_used, dist_km = res
        coords = [[node_map[nid]["lat"], node_map[nid]["lon"]] for nid in node_ids]
        all_verified = all(s.get("verified", False) for s in segs_used)
        # Assume conservative emergency convoy speed ~28 km/h
        eta_min = round((dist_km / 28.0) * 60.0, 1)
        return {
            "found": True,
            "algorithm": algorithm,
            "station_name": station["name"],
            "destination_name": dest["name"],
            "total_distance_km": dist_km,
            "estimated_time_min": eta_min,
            "is_provisional": not all_verified,
            "condition_status": "VERIFIED" if all_verified else "PROVISIONAL (unverified live road telemetry)",
            "node_path": [node_map[nid]["name"] for nid in node_ids],
            "coordinates": coords,
            "segments_used": segs_used,
            "excluded_segments": excluded_segments,
            "notes": [
                f"Computed via {algorithm.upper()} over {len(segs_used)} accessible corridor segment(s).",
                f"Excluded {len(excluded_segments)} blocked/flooded segment(s).",
            ],
        }

    primary_out = format_route(primary, "primary")

    alt_res = None
    if primary and len(primary[1]) >= 1:
        # Penalize primary edges so Dijkstra/A* discovers a genuinely distinct detour if one exists
        primary_edge_ids = {s["id"] for s in primary[1]}
        alt_res = _shortest_path(
            node_map,
            updated_segments,
            station_id,
            destination_id,
            algorithm=algorithm,
            penalized_ids=primary_edge_ids,
        )
        if alt_res and alt_res[0] == primary[0]:
            alt_res = None

    alt_out = format_route(alt_res, "alternative") if alt_res else None

    return {
        "mission_id": mission_id,
        "station": station,
        "destination": dest,
        "primary_route": primary_out,
        "alternative_route": alt_out,
        "road_network": updated_segments,
        "is_provisional": True,
        "disclaimer": (
            "Routes labeled PROVISIONAL rely on static/OSM-derived road graphs and operator-reported "
            "closures; live field verification is required prior to convoy dispatch."
        ),
    }
