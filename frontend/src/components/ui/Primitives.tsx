import type { ReactNode } from "react";
import type { TaskStatus } from "../../types/task";

export function SectionHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle: string;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">{title}</h1>
        <p className="mt-0.5 text-sm text-slate-400">{subtitle}</p>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

const STATUS_STYLES: Record<TaskStatus, string> = {
  planned: "border-purple-500/30 bg-purple-500/10 text-purple-300",
  awaiting_approval: "border-amber-400/35 bg-amber-500/15 text-amber-200",
  running: "border-amber-400/30 bg-amber-400/10 text-amber-300",
  completed: "border-sky-400/30 bg-sky-400/10 text-sky-300",
  verified: "border-emerald-400/30 bg-emerald-400/10 text-emerald-300",
  failed: "border-rose-400/30 bg-rose-400/10 text-rose-300",
  cancelled: "border-slate-500/30 bg-slate-500/10 text-slate-400",
};

export function StatusBadge({ status }: { status: TaskStatus }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium capitalize ${STATUS_STYLES[status]}`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          status === "running"
            ? "animate-ping bg-amber-400"
            : status === "awaiting_approval"
              ? "bg-amber-400"
              : status === "verified"
                ? "bg-emerald-400"
                : status === "failed"
                  ? "bg-rose-400"
                  : status === "completed"
                    ? "bg-sky-400"
                    : status === "cancelled"
                      ? "bg-slate-400"
                      : "bg-purple-400"
        }`}
      />
      {status.replace("_", " ")}
    </span>
  );
}

export function Card({
  children,
  className = "",
  highlighted = false,
}: {
  children: ReactNode;
  className?: string;
  highlighted?: boolean;
}) {
  return (
    <div
      className={`rounded-2xl shadow-card-dark transition-all duration-200 ${
        highlighted ? "glass-panel-purple shadow-purple-glow" : "glass-panel"
      } ${className}`}
    >
      {children}
    </div>
  );
}
