import { ShieldCheck, FileCheck2, Zap } from "lucide-react";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";

const STATS = [
  { icon: ShieldCheck, label: "Grounded evidence", value: "No hallucinated citations" },
  { icon: FileCheck2, label: "Exact page refs", value: "Verified against source PDF" },
  { icon: Zap, label: "Minutes, not days", value: "Full spec review" },
];

function scrollTo(id) {
  document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
}

export function Hero() {
  return (
    <section id="top" className="relative overflow-hidden py-24 md:py-32">
      <div className="pointer-events-none absolute inset-0 bg-grid-pattern" />
      <div className="pointer-events-none absolute left-1/2 top-0 h-[500px] w-[500px] -translate-x-1/2 rounded-full bg-bitcoin opacity-10 blur-[120px]" />

      <div className="relative mx-auto max-w-7xl px-6 text-center">
        <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-4 py-1.5 font-mono text-xs uppercase tracking-widest text-stardust">
          <span className="relative flex h-2 w-2">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-gold opacity-75" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-gold" />
          </span>
          AI review engine live
        </div>

        <h1 className="mx-auto max-w-4xl font-heading text-4xl font-bold leading-tight sm:text-5xl md:text-7xl">
          Submittal compliance,{" "}
          <span className="bg-gradient-to-r from-bitcoin to-gold bg-clip-text text-transparent">
            verified by AI.
          </span>
        </h1>

        <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-stardust md:text-lg">
          Upload a spec and a submittal. Get a page-cited PASS / FAIL / NEEDS INFO
          report in minutes — grounded in the actual document, not a guess.
        </p>

        <div className="mt-10 flex flex-wrap items-center justify-center gap-4">
          <Button size="lg" onClick={() => scrollTo("demo")}>
            Try the live demo
          </Button>
          <Button size="lg" variant="outline" onClick={() => scrollTo("savings")}>
            Calculate your savings
          </Button>
        </div>

        <div className="relative mx-auto mt-20 grid max-w-3xl grid-cols-1 gap-4 sm:grid-cols-3">
          {STATS.map((s, i) => (
            <Card
              key={s.label}
              glass
              className="animate-float p-6 text-left"
              style={{ animationDelay: `${i * 0.6}s` }}
            >
              <s.icon className="mb-3 h-5 w-5 text-bitcoin" strokeWidth={1.75} />
              <p className="font-heading text-sm font-semibold">{s.label}</p>
              <p className="mt-1 text-xs text-stardust">{s.value}</p>
            </Card>
          ))}
        </div>
      </div>
    </section>
  );
}
