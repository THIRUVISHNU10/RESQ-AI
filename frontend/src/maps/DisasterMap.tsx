import { useEffect } from 'react';
import {
  CircleMarker,
  LayersControl,
  MapContainer,
  Polyline,
  Popup,
  TileLayer,
  useMap,
} from 'react-leaflet';
import type { ComputedRoute, MapMarkerFeature, RouteSegment } from '../types';

function Recenter({ center, zoom }: { center: [number, number]; zoom: number }) {
  const map = useMap();
  useEffect(() => {
    map.setView(center, zoom);
  }, [center, zoom, map]);
  return null;
}

const RISK_COLORS: Record<string, string> = {
  CRITICAL: '#ef4444',
  HIGH: '#f97316',
  MODERATE: '#facc15',
  LOW: '#10b981',
};

const CATEGORY_COLOR: Record<string, string> = {
  person: '#00d8ff',
  vehicle: '#3b82f6',
  building: '#a855f7',
  affected_region: '#f97316',
  high_risk: '#ef4444',
  hospital: '#10b981',
  shelter: '#22c55e',
  rescue_station: '#facc15',
};

export function DisasterMap({
  center = [13.0418, 80.2341],
  zoom = 12,
  heightClass = 'h-[520px]',
  markers = [],
  roadSegments = [],
  primaryRoute = null,
  alternativeRoute = null,
}: {
  center?: [number, number];
  zoom?: number;
  heightClass?: string;
  markers?: MapMarkerFeature[];
  roadSegments?: RouteSegment[];
  primaryRoute?: ComputedRoute | null;
  alternativeRoute?: ComputedRoute | null;
}) {
  return (
    <div
      role="region"
      aria-label="Interactive Geo-Intelligence Disaster Map"
      className={`relative w-full overflow-hidden rounded-xl border border-slate-700/80 ${heightClass}`}
    >
      <MapContainer
        center={center}
        zoom={zoom}
        scrollWheelZoom
        className="h-full w-full"
      >
        <Recenter center={center} zoom={zoom} />
        <LayersControl position="topright">
          <LayersControl.BaseLayer checked name="OpenStreetMap Tactical Dark">
            <TileLayer
              attribution="&copy; OpenStreetMap contributors"
              url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
              className="tactical-osm-tiles"
            />
          </LayersControl.BaseLayer>
          <LayersControl.BaseLayer name="OpenStreetMap Standard">
            <TileLayer
              attribution="&copy; OpenStreetMap contributors"
              url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
          </LayersControl.BaseLayer>
          <LayersControl.BaseLayer name="Esri World Imagery (Static Reference)">
            <TileLayer
              attribution="Tiles &copy; Esri — Historical/Static reference imagery, NOT live feed"
              url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
            />
          </LayersControl.BaseLayer>
        </LayersControl>

        {roadSegments.map((seg) => {
          const color =
            seg.status === 'blocked'
              ? '#ef4444'
              : seg.status === 'flooded'
                ? '#f97316'
                : seg.status === 'restricted'
                  ? '#facc15'
                  : '#64748b';
          return (
            <Polyline
              key={seg.id}
              positions={seg.coordinates}
              pathOptions={{
                color,
                weight: seg.status === 'open' ? 3 : 4,
                dashArray: seg.status === 'open' ? undefined : '6 6',
                opacity: 0.78,
              }}
            >
              <Popup>
                <div className="space-y-1 text-xs">
                  <div className="font-semibold text-cyan-300">{seg.name}</div>
                  <div>Status: <span className="uppercase font-mono">{seg.status}</span></div>
                  <div>Distance: {seg.distance_km.toFixed(2)} km</div>
                  <div>Condition source: {seg.verified ? 'Verified report' : 'Provisional / Unverified'}</div>
                </div>
              </Popup>
            </Polyline>
          );
        })}

        {alternativeRoute?.found && alternativeRoute.coordinates.length > 1 && (
          <Polyline
            positions={alternativeRoute.coordinates}
            pathOptions={{ color: '#facc15', weight: 4, dashArray: '8 6', opacity: 0.85 }}
          >
            <Popup>
              <div className="text-xs">
                <div className="font-semibold text-yellow-300">Alternative Route</div>
                <div>{alternativeRoute.total_distance_km.toFixed(2)} km ({alternativeRoute.estimated_time_min.toFixed(0)} min)</div>
                <div className="text-slate-300">{alternativeRoute.condition_status}</div>
              </div>
            </Popup>
          </Polyline>
        )}

        {primaryRoute?.found && primaryRoute.coordinates.length > 1 && (
          <Polyline
            positions={primaryRoute.coordinates}
            pathOptions={{ color: '#00d8ff', weight: 5, opacity: 0.95 }}
          >
            <Popup>
              <div className="text-xs">
                <div className="font-semibold text-cyan-300">Recommended Rescue Route</div>
                <div>{primaryRoute.total_distance_km.toFixed(2)} km ({primaryRoute.estimated_time_min.toFixed(0)} min)</div>
                <div className="text-slate-300">{primaryRoute.condition_status}</div>
              </div>
            </Popup>
          </Polyline>
        )}

        {markers.map((m) => {
          const fillColor =
            (m.risk_level && RISK_COLORS[m.risk_level]) ||
            CATEGORY_COLOR[m.category] ||
            '#00d8ff';
          const radius =
            m.category === 'high_risk' || m.category === 'affected_region'
              ? 11
              : m.category === 'rescue_station' || m.category === 'hospital' || m.category === 'shelter'
                ? 8
                : 6;
          return (
            <CircleMarker
              key={m.id}
              center={[m.lat, m.lon]}
              radius={radius}
              pathOptions={{
                color: '#060b16',
                weight: 1.5,
                fillColor,
                fillOpacity: 0.88,
              }}
            >
              <Popup>
                <div className="space-y-1 text-xs min-w-[180px]">
                  <div className="font-semibold text-cyan-200">{m.label}</div>
                  <div className="font-mono text-[11px] text-slate-300">
                    {m.lat.toFixed(5)}, {m.lon.toFixed(5)}
                  </div>
                  <div>Category: <span className="capitalize">{m.category.replace('_', ' ')}</span></div>
                  {m.risk_level && (
                    <div>Risk Level: <span className="font-semibold">{m.risk_level}</span></div>
                  )}
                  {m.georef_status && (
                    <div>Georef: <span className="font-mono">{m.georef_status}</span></div>
                  )}
                  {m.uncertainty_meters !== null && m.uncertainty_meters !== undefined && (
                    <div>Uncertainty: ±{m.uncertainty_meters.toFixed(1)} m</div>
                  )}
                  {m.is_simulated && (
                    <div className="font-mono text-[10px] text-yellow-200">
                      SIMULATED DEMO RECORD
                    </div>
                  )}
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>

      {/* Map Legend */}
      <div
        role="region"
        aria-label="Map marker color legend"
        className="pointer-events-auto absolute bottom-3 left-3 z-[400] rounded-lg border border-slate-700/80 bg-[#080f1e]/95 px-3 py-2 text-[11px] text-slate-200 backdrop-blur"
      >
        <div className="mb-1.5 font-mono text-[10px] uppercase tracking-wider text-slate-300">
          Tactical Legend
        </div>
        <div className="grid grid-cols-2 gap-x-4 gap-y-1">
          <span className="flex items-center gap-1.5"><span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-red-500" /> Critical</span>
          <span className="flex items-center gap-1.5"><span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-orange-500" /> High Risk</span>
          <span className="flex items-center gap-1.5"><span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-yellow-400" /> Moderate / Station</span>
          <span className="flex items-center gap-1.5"><span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-emerald-500" /> Low / Hospital</span>
          <span className="flex items-center gap-1.5"><span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-cyan-400" /> Detected Person</span>
          <span className="flex items-center gap-1.5"><span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-blue-500" /> Detected Vehicle</span>
        </div>
      </div>
    </div>
  );
}
