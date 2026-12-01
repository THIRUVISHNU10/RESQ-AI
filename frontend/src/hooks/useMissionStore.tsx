import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from 'react';
import { api, getWebSocketUrl } from '../services/api';
import type { Mission } from '../types';

export interface WsEvent {
  type: string;
  mission_id?: number;
  agent_name?: string;
  status?: string;
  message?: string;
  progress?: number;
  timestamp: string;
  payload?: Record<string, unknown>;
}

interface MissionContextValue {
  missions: Mission[];
  activeMission: Mission | null;
  setActiveMissionId: (id: number | null) => void;
  refreshMissions: () => Promise<void>;
  loadDemoMission: () => Promise<Mission | null>;
  loadingMissions: boolean;
  demoLoading: boolean;
  backendOnline: boolean;
  yoloAvailable: boolean;
  wsConnected: boolean;
  wsEvents: WsEvent[];
  clearWsEvents: () => void;
  lastError: string | null;
  setLastError: (err: string | null) => void;
}

const MissionContext = createContext<MissionContextValue | undefined>(undefined);

export function MissionProvider({ children }: { children: React.ReactNode }) {
  const [missions, setMissions] = useState<Mission[]>([]);
  const [activeMissionId, setActiveMissionId] = useState<number | null>(null);
  const [loadingMissions, setLoadingMissions] = useState(true);
  const [demoLoading, setDemoLoading] = useState(false);
  const [backendOnline, setBackendOnline] = useState(false);
  const [yoloAvailable, setYoloAvailable] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [wsEvents, setWsEvents] = useState<WsEvent[]>([]);
  const [lastError, setLastError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const checkHealth = useCallback(async () => {
    try {
      const h = await api.health();
      setBackendOnline(h.status === 'ok');
      setYoloAvailable(Boolean(h.yolo_available));
    } catch {
      setBackendOnline(false);
      setYoloAvailable(false);
    }
  }, []);

  const refreshMissions = useCallback(async () => {
    setLoadingMissions(true);
    try {
      const data = await api.listMissions();
      setMissions(data);
      setBackendOnline(true);
      setActiveMissionId((prev) => {
        if (prev && data.some((m) => m.id === prev)) return prev;
        return data.length > 0 ? data[0].id : null;
      });
    } catch (err) {
      setBackendOnline(false);
      setLastError(err instanceof Error ? err.message : 'Unable to fetch missions');
    } finally {
      setLoadingMissions(false);
    }
  }, []);

  useEffect(() => {
    void checkHealth();
    void refreshMissions();
    const timer = window.setInterval(() => void checkHealth(), 15000);
    return () => window.clearInterval(timer);
  }, [checkHealth, refreshMissions]);

  useEffect(() => {
    if (!activeMissionId || !backendOnline) {
      setWsConnected(false);
      return;
    }
    try {
      const ws = new WebSocket(getWebSocketUrl(activeMissionId));
      wsRef.current = ws;
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onerror = () => setWsConnected(false);
      ws.onmessage = (evt) => {
        try {
          const parsed = JSON.parse(evt.data) as WsEvent;
          setWsEvents((prev) => [parsed, ...prev].slice(0, 60));
        } catch {
          // Ignore non-JSON heartbeat payloads
        }
      };
      return () => {
        ws.close();
        wsRef.current = null;
      };
    } catch {
      setWsConnected(false);
    }
  }, [activeMissionId, backendOnline]);

  const loadDemoMission = useCallback(async () => {
    setDemoLoading(true);
    setLastError(null);
    try {
      const res = await api.loadDemoMission();
      await refreshMissions();
      setActiveMissionId(res.mission.id);
      return res.mission;
    } catch (err) {
      setLastError(err instanceof Error ? err.message : 'Failed to load demo mission');
      return null;
    } finally {
      setDemoLoading(false);
    }
  }, [refreshMissions]);

  const activeMission = missions.find((m) => m.id === activeMissionId) || null;

  return (
    <MissionContext.Provider
      value={{
        missions,
        activeMission,
        setActiveMissionId,
        refreshMissions,
        loadDemoMission,
        loadingMissions,
        demoLoading,
        backendOnline,
        yoloAvailable,
        wsConnected,
        wsEvents,
        clearWsEvents: () => setWsEvents([]),
        lastError,
        setLastError,
      }}
    >
      {children}
    </MissionContext.Provider>
  );
}

export function useMissionStore() {
  const ctx = useContext(MissionContext);
  if (!ctx) {
    throw new Error('useMissionStore must be used inside MissionProvider');
  }
  return ctx;
}
