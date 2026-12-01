import { useEffect, useState } from 'react';
import { Navigation, Route as RouteIcon } from 'lucide-react';
import {
  DisclaimerBanner,
  PageHeader,
  Panel,
  StatusPill,
} from '../components/TacticalUI';
import { useMissionStore } from '../hooks/useMissionStore';
import { DisasterMap } from '../maps/DisasterMap';
import { api } from '../services/api';
import type { MapMarkerFeature, RoutePlanResponse, RouteSegment } from '../types';

export function RouteIntelligencePage() {
  const { activeMission } = useMissionStore();
  const [stations, setStations] = useState<
    Array<{ id: string; name: string; lat: number; lon: number }>
  >([]);
  const [destinations, setDestinations] = useState<
    Array<{ id: string; name: string; lat: number; lon: number }>
  >([]);
  const [roadNetwork, setRoadNetwork] = useState<RouteSegment[]>([]);
  const [stationId, setStationId] = useState('');
  const [destinationId, setDestinationId] = useState('');
  const [algorithm, setAlgorithm] = useState<'dijkstra' | 'astar'>('dijkstra');
  const [blockedIds, setBlockedIds] = useState<string[]>([]);
  const [floodedIds, setFloodedIds] = useState<string[]>([]);
  const [plan, setPlan] = useState<RoutePlanResponse | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!activeMission) return;
    api.getRouteOptions(activeMission.id).then((res) => {
      setStations(res.stations);
      setDestinations(res.destinations);
      setRoadNetwork(res.road_network);
      if (res.stations[0]) setStationId(res.stations[0].id);
      if (res.destinations[0]) setDestinationId(res.destinations[0].id);
      setBlockedIds(res.road_network.filter((s) => s.status === 'blocked').map((s) => s.id));
      setFloodedIds(res.road_network.filter((s) => s.status === 'flooded').map((s) => s.id));
    });
  }, [activeMission?.id]);

  const toggleHazard = (id: string, kind: 'blocked' | 'flooded') => {
    if (kind === 'blocked') {
      setBlockedIds((prev) =>
        prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
      );
    } else {
      setFloodedIds((prev) =>
        prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
      );
    }
  };

  const handlePlanRoute = async () => {
    if (!activeMission || !stationId || !destinationId) return;
    setBusy(true);
    try {
      const res = await api.planRoute({
        mission_id: activeMission.id,
        station_id: stationId,
        destination_id: destinationId,
        algorithm,
        blocked_segment_ids: blockedIds,
        flooded_segment_ids: floodedIds,
      });
      setPlan(res);
    } finally {
      setBusy(false);
    }
  };

  const mapMarkers: MapMarkerFeature[] = [
    ...stations.map((s) => ({
      id: `st-${s.id}`,
      category: 'rescue_station' as const,
      label: s.name,
      lat: s.lat,
      lon: s.lon,
      details: {},
    })),
    ...destinations.map((d) => ({
      id: `dst-${d.id}`,
      category: 'high_risk' as const,
      label: d.name,
      lat: d.lat,
      lon: d.lon,
      risk_level: 'CRITICAL' as const,
      details: {},
    })),
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Route Intelligence System"
        description="Graph-based Dijkstra / A* rescue routing excluding reported blocked and flooded corridors."
      />

      <DisclaimerBanner
        tone="warning"
        title="Provisional Route Notice"
        text="When live verified traffic/telemetry feeds are unavailable, computed paths are explicitly labelled PROVISIONAL based on the loaded road graph and operator-marked closures."
      />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Panel
          title="Route Configuration"
          subtitle="Select origin station, target zone, and road hazards"
          rightSlot={<RouteIcon className="h-4 w-4 text-cyan-400" aria-hidden="true" />}
        >
          <div className="space-y-3 text-xs">
            <div>
              <label htmlFor="route-station-select" className="mb-1 block text-slate-300">
                Rescue Station
              </label>
              <select
                id="route-station-select"
                value={stationId}
                onChange={(e) => setStationId(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-slate-100"
              >
                {stations.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="route-dest-select" className="mb-1 block text-slate-300">
                Affected Destination
              </label>
              <select
                id="route-dest-select"
                value={destinationId}
                onChange={(e) => setDestinationId(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-slate-100"
              >
                {destinations.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="route-algo-select" className="mb-1 block text-slate-300">
                Pathfinding Algorithm
              </label>
              <select
                id="route-algo-select"
                value={algorithm}
                onChange={(e) => setAlgorithm(e.target.value as 'dijkstra' | 'astar')}
                className="w-full rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-slate-100"
              >
                <option value="dijkstra">Dijkstra Shortest Safe Path</option>
                <option value="astar">A* Heuristic Shortest Safe Path</option>
              </select>
            </div>

            <div>
              <div className="mb-1.5 font-mono text-[11px] uppercase text-slate-300">
                Road Segment Conditions (Exclude Inaccessible)
              </div>
              <div className="max-h-56 space-y-1.5 overflow-y-auto pr-1">
                {roadNetwork.map((seg) => {
                  const isBlocked = blockedIds.includes(seg.id);
                  const isFlooded = floodedIds.includes(seg.id);
                  return (
                    <div
                      key={seg.id}
                      className="flex items-center justify-between rounded border border-slate-800 bg-navy-900/70 px-2.5 py-1.5"
                    >
                      <div className="min-w-0 pr-2">
                        <div className="truncate font-semibold text-slate-100">{seg.name}</div>
                        <div className="font-mono text-[10px] text-slate-300">
                          {seg.distance_km.toFixed(2)} km
                        </div>
                      </div>
                      <div className="flex shrink-0 gap-1.5">
                        <button
                          type="button"
                          aria-pressed={isBlocked}
                          aria-label={`Mark ${seg.name} as blocked`}
                          onClick={() => toggleHazard(seg.id, 'blocked')}
                          className={`rounded px-2 py-0.5 font-mono text-[10px] ${
                            isBlocked
                              ? 'bg-red-500/30 text-red-200 border border-red-500/50'
                              : 'bg-slate-800 text-slate-300'
                          }`}
                        >
                          Blocked
                        </button>
                        <button
                          type="button"
                          aria-pressed={isFlooded}
                          aria-label={`Mark ${seg.name} as flooded`}
                          onClick={() => toggleHazard(seg.id, 'flooded')}
                          className={`rounded px-2 py-0.5 font-mono text-[10px] ${
                            isFlooded
                              ? 'bg-orange-500/30 text-orange-200 border border-orange-500/50'
                              : 'bg-slate-800 text-slate-300'
                          }`}
                        >
                          Flooded
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <button
              type="button"
              disabled={busy || !stationId || !destinationId}
              aria-busy={busy}
              onClick={() => void handlePlanRoute()}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 px-4 py-2.5 font-mono text-xs font-bold uppercase text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
            >
              <Navigation className="h-4 w-4" aria-hidden="true" />
              {busy ? 'COMPUTING ROUTE...' : 'CALCULATE RESCUE ROUTES'}
            </button>
          </div>
        </Panel>

        <Panel
          title="Interactive Route Map & Path Comparison"
          subtitle="Cyan: primary route • Yellow dashed: alternative route"
          className="lg:col-span-2"
        >
          <DisasterMap
            center={
              stations[0]
                ? [stations[0].lat, stations[0].lon]
                : [13.0418, 80.2341]
            }
            zoom={12}
            heightClass="h-[400px]"
            markers={mapMarkers}
            roadSegments={plan?.road_network || roadNetwork}
            primaryRoute={plan?.primary_route || null}
            alternativeRoute={plan?.alternative_route || null}
          />

          {plan && (
            <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2 text-xs">
              <div className="rounded-lg border border-cyan-500/40 bg-navy-900/80 p-3 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-cyan-300">PRIMARY ROUTE</span>
                  <StatusPill
                    status={plan.primary_route.is_provisional ? 'pending' : 'completed'}
                    label={plan.primary_route.is_provisional ? 'PROVISIONAL' : 'VERIFIED'}
                  />
                </div>
                {plan.primary_route.found ? (
                  <>
                    <div className="font-mono text-sm text-white">
                      {plan.primary_route.total_distance_km.toFixed(2)} km •{' '}
                      {plan.primary_route.estimated_time_min.toFixed(0)} min est.
                    </div>
                    <div className="text-slate-300">
                      Path: {plan.primary_route.node_path.join(' → ')}
                    </div>
                  </>
                ) : (
                  <div className="text-red-300">No accessible primary route under current closures.</div>
                )}
              </div>

              <div className="rounded-lg border border-yellow-400/35 bg-navy-900/80 p-3 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-yellow-200">ALTERNATIVE ROUTE</span>
                  <StatusPill status="pending" label="BACKUP" />
                </div>
                {plan.alternative_route?.found ? (
                  <>
                    <div className="font-mono text-sm text-white">
                      {plan.alternative_route.total_distance_km.toFixed(2)} km •{' '}
                      {plan.alternative_route.estimated_time_min.toFixed(0)} min est.
                    </div>
                    <div className="text-slate-300">
                      Path: {plan.alternative_route.node_path.join(' → ')}
                    </div>
                  </>
                ) : (
                  <div className="text-slate-300">No distinct alternative path available.</div>
                )}
              </div>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
