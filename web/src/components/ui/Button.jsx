import { cva } from "class-variance-authority";
import { cn } from "../../lib/cn";

const button = cva(
  "inline-flex items-center justify-center gap-2 rounded-full font-body font-semibold transition-all duration-300 disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-bitcoin",
  {
    variants: {
      variant: {
        primary:
          "bg-gradient-to-r from-burnt to-bitcoin text-white uppercase tracking-wider shadow-glow-orange hover:scale-105 hover:shadow-glow-orange-lg",
        outline:
          "bg-transparent border-2 border-white/20 text-white hover:border-white hover:bg-white/10",
        ghost: "bg-transparent text-white hover:bg-white/10 hover:text-bitcoin",
        link: "bg-transparent text-bitcoin hover:underline p-0 h-auto",
      },
      size: {
        default: "h-11 px-6 text-sm",
        lg: "h-12 px-8 text-base",
        sm: "h-9 px-4 text-xs",
      },
    },
    defaultVariants: { variant: "primary", size: "default" },
  }
);

export function Button({ className, variant, size, ...props }) {
  return <button className={cn(button({ variant, size }), className)} {...props} />;
}
