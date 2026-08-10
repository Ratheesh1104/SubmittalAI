import { cn } from "../../lib/cn";

export function Card({ className, glass = false, interactive = true, ...props }) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-white/10 transition-all duration-300",
        glass
          ? "bg-black/40 backdrop-blur-lg"
          : cn(
              "bg-matter",
              interactive &&
                "hover:-translate-y-1 hover:border-bitcoin/50 hover:shadow-glow-card"
            ),
        className
      )}
      {...props}
    />
  );
}
