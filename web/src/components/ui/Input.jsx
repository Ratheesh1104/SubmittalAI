import { cn } from "../../lib/cn";

export function Input({ className, ...props }) {
  return (
    <input
      className={cn(
        "h-12 w-full rounded-lg border-b-2 border-white/20 bg-black/50 px-4 py-2 text-sm text-white transition-all duration-200 placeholder:text-white/30 focus-visible:border-bitcoin focus-visible:shadow-[0_10px_20px_-10px_rgba(247,147,26,0.3)] focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-50",
        className
      )}
      {...props}
    />
  );
}
