import {
  useConnectionStatus,
  type ConnectionStatus,
} from "../services/realtime";

const BADGES: Record<ConnectionStatus, { label: string; className: string }> = {
  connected: {
    label: "Live: connected",
    className: "border-emerald-300 bg-emerald-50 text-emerald-700",
  },
  connecting: {
    label: "Live: retrying…",
    className: "border-amber-300 bg-amber-50 text-amber-700",
  },
  down: {
    label: "Live: offline",
    className: "border-red-300 bg-red-50 text-red-700",
  },
};

export default function ConnectionBadge() {
  const badge = BADGES[useConnectionStatus()];

  return (
    <span className={`rounded-full border px-3 py-1 text-sm ${badge.className}`}>
      {badge.label}
    </span>
  );
}