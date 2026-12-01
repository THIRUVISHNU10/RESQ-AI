import { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Eye,
  FileText,
  FolderKanban,
  Layers,
  LayoutDashboard,
  MapPin,
  Menu,
  Radio,
  Route,
  Settings,
  ShieldAlert,
  Sparkles,
  Truck,
  X,
} from 'lucide-react';
import { useMissionStore } from '../hooks/useMissionStore';

const NAV_ITEMS = [
  { to: '/', label: 'Overview Dashboard', icon: LayoutDashboard },
  { to: '/missions', label: 'Mission Management', icon: FolderKanban },
  { to: '/vision', label: 'Image & Video Analysis', icon: Eye },
  { to: '/damage', label: 'Damage Assessment', icon: Layers },
  { to: '/map', label: 'Geo-Intelligence Map', icon: MapPin },
  { to: '/agents', label: 'AI Agent Control Center', icon: Cpu },
  { to: '/risk', label: 'Risk Analysis', icon: AlertTriangle },
  { to: '/routes', label: 'Route Intelligence', icon: Route },
  { to: '/resources', label: 'Resource Allocation', icon: Truck },
  { to: '/reports', label: 'Reports & Analytics', icon: FileText },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export function CommandLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const {
    missions,
    activeMission,
    setActiveMissionId,
    loadDemoMission,
    demoLoading,
    backendOnline,
    yoloAvailable,
    wsConnected,
  } = useMissionStore();

  const navContent = (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-slate-800/90 px-4 py-4">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div
            aria-hidden="true"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-cyan-400/40 bg-cyan-500/15 text-cyan-300 shadow-glowCyan"
          >
            <ShieldAlert className="h-5 w-5" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="font-display text-base font-bold tracking-wider text-white">
                RESQ<span className="text-cyan-400">-AI</span>
              </div>
              <div className="truncate font-mono text-[10px] uppercase tracking-widest text-slate-300">
                COMMAND CENTER
              </div>
            </div>
          )}
        </div>
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          className="hidden lg:inline-flex h-7 w-7 items-center justify-center rounded border border-slate-700/80 bg-navy-900 text-slate-300 hover:border-cyan-400/50 hover:text-cyan-200"
          aria-label={collapsed ? 'Expand sidebar navigation' : 'Collapse sidebar navigation'}
          aria-expanded={!collapsed}
        >
          {collapsed ? (
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          ) : (
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          )}
        </button>
      </div>

      <nav aria-label="Primary navigation" className="flex-1 space-y-1 overflow-y-auto px-2.5 py-3">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all ${
                isActive
                  ? 'border border-cyan-400/40 bg-cyan-500/15 text-cyan-100 shadow-glowCyan'
                  : 'border border-transparent text-slate-300 hover:border-slate-800 hover:bg-slate-800/50 hover:text-white'
              }`
            }
            aria-label={collapsed ? label : undefined}
            title={collapsed ? label : undefined}
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
            {!collapsed && <span className="truncate">{label}</span>}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-slate-800/90 p-3">
        {!collapsed ? (
          <div
            role="status"
            aria-label="System engine telemetry status"
            className="space-y-1.5 rounded-lg border border-slate-800 bg-navy-900/90 p-2.5 text-[11px]"
          >
            <div className="flex items-center justify-between">
              <span className="font-mono text-slate-300">ENGINE</span>
              <span className={backendOnline ? 'font-mono text-emerald-300' : 'font-mono text-red-300'}>
                {backendOnline ? 'ONLINE' : 'OFFLINE'}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="font-mono text-slate-300">YOLO CPU</span>
              <span className={yoloAvailable ? 'font-mono text-cyan-300' : 'font-mono text-yellow-200'}>
                {yoloAvailable ? 'READY' : 'LAZY LOAD'}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="font-mono text-slate-300">TELEMETRY WS</span>
              <span className={wsConnected ? 'font-mono text-emerald-300' : 'font-mono text-slate-300'}>
                {wsConnected ? 'STREAMING' : 'IDLE'}
              </span>
            </div>
          </div>
        ) : (
          <div className="flex justify-center">
            <span
              role="status"
              aria-label={backendOnline ? 'Backend Online' : 'Backend Offline'}
              className={`h-2.5 w-2.5 rounded-full ${
                backendOnline ? 'bg-emerald-400' : 'bg-red-400'
              }`}
              title={backendOnline ? 'Backend Online' : 'Backend Offline'}
            />
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#060b16] text-slate-100 tactical-grid">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-cyan-400 focus:px-4 focus:py-2 focus:font-mono focus:text-xs focus:font-bold focus:text-slate-950"
      >
        Skip to main content
      </a>

      {/* Desktop Sidebar */}
      <aside
        aria-label="Command center sidebar"
        className={`hidden lg:flex shrink-0 flex-col border-r border-slate-800/90 bg-[#080f1e]/95 backdrop-blur transition-all duration-200 ${
          collapsed ? 'w-[74px]' : 'w-64'
        }`}
      >
        {navContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation menu"
          className="fixed inset-0 z-50 flex lg:hidden"
        >
          <button
            type="button"
            aria-label="Close navigation menu overlay"
            className="fixed inset-0 bg-black/70"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-72 flex-col border-r border-slate-800 bg-[#080f1e]">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation menu"
              className="absolute right-3 top-4 rounded p-1 text-slate-300 hover:text-white"
            >
              <X className="h-5 w-5" aria-hidden="true" />
            </button>
            {navContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-[#070d1b]/90 px-4 py-3 backdrop-blur sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-700 bg-navy-900 text-slate-200 lg:hidden"
                aria-label="Open navigation menu"
                aria-expanded={mobileOpen}
              >
                <Menu className="h-5 w-5" aria-hidden="true" />
              </button>
              <div>
                <div className="flex items-center gap-2">
                  <Radio className="h-3.5 w-3.5 text-cyan-400 animate-pulse" aria-hidden="true" />
                  <span className="font-mono text-[11px] uppercase tracking-widest text-cyan-200">
                    FROM DISASTER DETECTION TO INTELLIGENT RESCUE
                  </span>
                </div>
                <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-slate-300">
                  <label htmlFor="active-mission-select">Active Mission:</label>
                  <select
                    id="active-mission-select"
                    value={activeMission?.id ?? ''}
                    onChange={(e) =>
                      setActiveMissionId(e.target.value ? Number(e.target.value) : null)
                    }
                    className="rounded border border-slate-700 bg-navy-900 px-2.5 py-1 font-mono text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
                  >
                    {missions.length === 0 && <option value="">No missions loaded</option>}
                    {missions.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.mission_code} — {m.name} {m.is_demo ? '[DEMO]' : ''}
                      </option>
                    ))}
                  </select>
                  {activeMission?.is_demo && (
                    <span className="rounded border border-yellow-400/40 bg-yellow-400/15 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-yellow-200">
                      SIMULATION / DEMONSTRATION MODE
                    </span>
                  )}
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={() => void loadDemoMission()}
                disabled={demoLoading}
                aria-busy={demoLoading}
                className="inline-flex items-center gap-2 rounded-lg border border-cyan-400/50 bg-cyan-500/15 px-3.5 py-2 font-mono text-xs font-semibold uppercase tracking-wider text-cyan-100 transition hover:bg-cyan-500/25 disabled:opacity-50"
              >
                <Sparkles className="h-3.5 w-3.5 text-cyan-300" aria-hidden="true" />
                {demoLoading ? 'LOADING DEMO...' : 'LOAD DEMO MISSION'}
              </button>
            </div>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 p-4 sm:p-6 focus:outline-none">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
