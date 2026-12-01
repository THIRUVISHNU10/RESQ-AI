import React, { useId } from 'react';
import { motion } from 'framer-motion';
import type { ConcernLevel, RiskLevel } from '../types';

export function RiskBadge({ level }: { level: RiskLevel | string }) {
  const normalized = level.toUpperCase();
  const styles: Record<string, string> = {
    CRITICAL: 'bg-red-500/15 text-red-300 border-red-500/40',
    HIGH: 'bg-orange-500/15 text-orange-300 border-orange-500/40',
    MODERATE: 'bg-yellow-400/15 text-yellow-200 border-yellow-400/40',
    LOW: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 font-mono text-[11px] font-semibold uppercase tracking-wider ${
        styles[normalized] || 'bg-slate-700/40 text-slate-200 border-slate-600'
      }`}
    >
      <span
        aria-hidden="true"
        className={`h-1.5 w-1.5 rounded-full ${
          normalized === 'CRITICAL'
            ? 'bg-red-400 animate-pulse'
            : normalized === 'HIGH'
              ? 'bg-orange-400'
              : normalized === 'MODERATE'
                ? 'bg-yellow-300'
                : 'bg-emerald-400'
        }`}
      />
      {normalized}
    </span>
  );
}

export function ConcernBadge({ level }: { level: ConcernLevel | string }) {
  const styles: Record<string, string> = {
    'Critical concern': 'bg-red-500/15 text-red-300 border-red-500/40',
    'High concern': 'bg-orange-500/15 text-orange-300 border-orange-500/40',
    'Moderate concern': 'bg-yellow-400/15 text-yellow-200 border-yellow-400/40',
    'Low concern': 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  };
  return (
    <span
      className={`inline-flex items-center rounded border px-2.5 py-0.5 font-mono text-[11px] font-semibold ${
        styles[level] || 'bg-slate-700/40 text-slate-200 border-slate-600'
      }`}
    >
      {level}
    </span>
  );
}

export function StatusPill({
  status,
  label,
}: {
  status: string;
  label?: string;
}) {
  const s = status.toLowerCase();
  const color =
    s === 'completed' || s === 'approved' || s === 'online' || s === 'georeferenced'
      ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35'
      : s === 'running' || s === 'processing' || s === 'pending_approval'
        ? 'bg-cyan-500/15 text-cyan-200 border-cyan-500/40'
        : s === 'failed' || s === 'rejected' || s === 'unreferenced'
          ? 'bg-red-500/15 text-red-300 border-red-500/35'
          : 'bg-yellow-500/15 text-yellow-200 border-yellow-500/35';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-[11px] uppercase tracking-wide ${color}`}
    >
      {s === 'running' && (
        <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-cyan-400 animate-ping" />
      )}
      {label || status}
    </span>
  );
}

export function Panel({
  title,
  subtitle,
  rightSlot,
  children,
  className = '',
}: {
  title?: string;
  subtitle?: string;
  rightSlot?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  const headingId = useId();
  return (
    <motion.section
      aria-labelledby={title ? headingId : undefined}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
      className={`panel-surface rounded-xl p-4 sm:p-5 ${className}`}
    >
      {(title || rightSlot) && (
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3 border-b border-slate-800/80 pb-3">
          <div>
            {title && (
              <h2
                id={headingId}
                className="font-display text-sm font-semibold uppercase tracking-wider text-cyan-100"
              >
                {title}
              </h2>
            )}
            {subtitle && (
              <p className="mt-0.5 text-xs text-slate-300">{subtitle}</p>
            )}
          </div>
          {rightSlot && <div className="flex items-center gap-2">{rightSlot}</div>}
        </div>
      )}
      {children}
    </motion.section>
  );
}

export function MetricTile({
  label,
  value,
  sublabel,
  icon,
  accent = 'cyan',
}: {
  label: string;
  value: string | number;
  sublabel?: string;
  icon: React.ReactNode;
  accent?: 'cyan' | 'blue' | 'amber' | 'orange' | 'red' | 'emerald';
}) {
  const accentRing: Record<string, string> = {
    cyan: 'border-cyan-500/25 text-cyan-300',
    blue: 'border-blue-500/25 text-blue-300',
    amber: 'border-yellow-400/25 text-yellow-300',
    orange: 'border-orange-500/25 text-orange-300',
    red: 'border-red-500/30 text-red-300',
    emerald: 'border-emerald-500/25 text-emerald-300',
  };

  return (
    <motion.div
      whileHover={{ y: -2 }}
      className="panel-surface rounded-xl p-4 transition-colors hover:border-cyan-400/35"
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-wider text-slate-300">
            {label}
          </p>
          <p className="mt-1.5 font-display text-2xl font-bold tracking-tight text-slate-50">
            {value}
          </p>
          {sublabel && (
            <p className="mt-1 font-mono text-[11px] text-slate-300">{sublabel}</p>
          )}
        </div>
        <div
          aria-hidden="true"
          className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border bg-navy-900/80 ${accentRing[accent]}`}
        >
          {icon}
        </div>
      </div>
    </motion.div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 className="font-display text-xl sm:text-2xl font-bold tracking-tight text-white">
          {title}
        </h1>
        <p className="mt-1 text-sm text-slate-300">{description}</p>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

export function DisclaimerBanner({
  title,
  text,
  tone = 'info',
}: {
  title: string;
  text: string;
  tone?: 'info' | 'warning' | 'simulation';
}) {
  const tones = {
    info: 'border-cyan-500/35 bg-cyan-500/10 text-cyan-100',
    warning: 'border-orange-500/40 bg-orange-500/10 text-orange-100',
    simulation: 'border-yellow-400/45 bg-yellow-400/10 text-yellow-100',
  };
  return (
    <div
      role={tone === 'warning' ? 'alert' : 'status'}
      aria-live="polite"
      className={`rounded-lg border px-3.5 py-2.5 text-xs ${tones[tone]}`}
    >
      <span className="font-mono font-semibold uppercase tracking-wider">{title}: </span>
      <span>{text}</span>
    </div>
  );
}
