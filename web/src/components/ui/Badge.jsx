import { cn } from "../../lib/cn";

const STATUS_STYLES = {
  PASS: "bg-gold/10 text-gold border-gold/40",
  FAIL: "bg-red-500/10 text-red-400 border-red-500/40",
  "NEEDS INFO": "bg-stardust/10 text-stardust border-stardust/40",
};

export function StatusBadge({ status }) {
  return (
    <span
      className={cn(
        "inline-flex items-center whitespace-nowrap rounded-lg border px-2.5 py-1 font-mono text-xs uppercase tracking-wider",
        STATUS_STYLES[status] || STATUS_STYLES["NEEDS INFO"]
      )}
    >
      {status}
    </span>
  );
}
