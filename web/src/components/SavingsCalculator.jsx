import { useMemo, useState } from "react";
import { TrendingDown } from "lucide-react";
import { Card } from "./ui/Card";
import { Input } from "./ui/Input";

const DEFAULT_SCENARIOS = [
  {
    id: "none",
    label: "Minimal to zero impact",
    desc: "Caught early. Rejection causes no impact to the project.",
    cost: 0,
    percent: 25,
  },
  {
    id: "workflow",
    label: "Workflow adjustment",
    desc: "Forces a sequencing change or alternative selection — about 2 hours of coordination.",
    cost: 500,
    percent: 65,
  },
  {
    id: "rework",
    label: "Delay + rework",
    desc: "Causes field or detailing rework — extra labor, equipment, or overhead to resolve.",
    cost: 2000,
    percent: 9,
  },
  {
    id: "major",
    label: "Major project delay",
    desc: "Impacts project completion and may trigger liquidated damages.",
    cost: 30000,
    percent: 1,
  },
];

const currency = (n) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

// Browsers don't strip a leading zero from a number input while it's still
// focused (only on blur) — trim it as typed so "0" + "500" can't render as
// the literal string "0500".
const stripLeadingZero = (value) => value.replace(/^0+(?=\d)/, "");

export function SavingsCalculator() {
  // Kept as raw strings, not numbers — a controlled <input type="number">
  // bound to a Number state fights the browser's own cursor handling on
  // every keystroke (typing "200" over a "0" renders "0200"). Numbers are
  // only coerced where the math actually needs them, below.
  const [totalSubmittals, setTotalSubmittals] = useState("2000");
  const [rejectionRate, setRejectionRate] = useState(35);
  const [scenarios, setScenarios] = useState(DEFAULT_SCENARIOS);

  const percentSum = scenarios.reduce((sum, s) => sum + Number(s.percent || 0), 0);

  const { avgCost, rejectedSubmittals, totalAnnualCost } = useMemo(() => {
    const avg = scenarios.reduce((sum, s) => sum + Number(s.cost || 0) * (Number(s.percent || 0) / 100), 0);
    const rejected = Number(totalSubmittals || 0) * (rejectionRate / 100);
    return { avgCost: avg, rejectedSubmittals: rejected, totalAnnualCost: avg * rejected };
  }, [scenarios, totalSubmittals, rejectionRate]);

  function updateScenario(id, field, value) {
    setScenarios((prev) => prev.map((s) => (s.id === id ? { ...s, [field]: value } : s)));
  }

  return (
    <section id="savings" className="bg-matter py-24">
      <div className="mx-auto max-w-5xl px-6">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="font-heading text-2xl font-semibold md:text-4xl">
            Calculate your{" "}
            <span className="bg-gradient-to-r from-bitcoin to-gold bg-clip-text text-transparent">
              savings
            </span>
          </h2>
          <p className="mt-4 text-stardust">
            See how much AI-verified submittal review could save your projects a year.
          </p>
        </div>

        <div className="mt-12 grid gap-6 lg:grid-cols-[1fr_320px]">
          <Card className="space-y-8 p-8" interactive={false}>
            <div className="grid gap-6 sm:grid-cols-2">
              <div>
                <label className="mb-2 block font-mono text-xs uppercase tracking-widest text-stardust">
                  Total submittals per year
                </label>
                <Input
                  type="number"
                  min={0}
                  value={totalSubmittals}
                  onChange={(e) => setTotalSubmittals(stripLeadingZero(e.target.value))}
                />
              </div>
              <div>
                <label className="mb-2 flex justify-between font-mono text-xs uppercase tracking-widest text-stardust">
                  <span>Rejection rate</span>
                  <span className="text-bitcoin">{rejectionRate}%</span>
                </label>
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={rejectionRate}
                  onChange={(e) => setRejectionRate(Number(e.target.value))}
                  className="h-12 w-full"
                  style={{ accentColor: "#F7931A" }}
                />
              </div>
            </div>

            <div>
              <div className="mb-4 flex items-center justify-between">
                <p className="font-mono text-xs uppercase tracking-widest text-stardust">
                  Outcome scenarios
                </p>
                <p
                  className={
                    "font-mono text-xs " + (percentSum === 100 ? "text-gold" : "text-red-400")
                  }
                >
                  {percentSum}% of rejections allocated
                </p>
              </div>

              <div className="space-y-5">
                {scenarios.map((s) => (
                  <div key={s.id} className="border-b border-white/5 pb-5 last:border-0">
                    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                      <p className="font-heading text-sm font-semibold">{s.label}</p>
                      <p className="text-xs text-stardust">{s.desc}</p>
                    </div>
                    <div className="mt-3 grid grid-cols-[100px_1fr_56px] items-center gap-4">
                      <div className="flex items-center gap-1 font-mono text-sm">
                        <span className="text-stardust">$</span>
                        <input
                          type="number"
                          min={0}
                          value={s.cost}
                          onChange={(e) => updateScenario(s.id, "cost", stripLeadingZero(e.target.value))}
                          className="w-full border-b border-white/20 bg-transparent py-1 text-white focus:border-bitcoin focus:outline-none"
                        />
                      </div>
                      <input
                        type="range"
                        min={0}
                        max={100}
                        value={s.percent}
                        onChange={(e) => updateScenario(s.id, "percent", Number(e.target.value))}
                        className="w-full"
                        style={{ accentColor: "#F7931A" }}
                      />
                      <span className="text-right font-mono text-sm text-bitcoin">{s.percent}%</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </Card>

          <div className="flex flex-col gap-4">
            <Card glass className="p-6 text-center">
              <p className="font-mono text-xs uppercase tracking-widest text-stardust">
                Average cost per resubmittal
              </p>
              <p className="mt-2 font-heading text-3xl font-bold">{currency(avgCost)}</p>
            </Card>

            <Card className="p-6 text-center shadow-glow-orange" interactive={false}>
              <TrendingDown className="mx-auto mb-2 h-6 w-6 text-gold" strokeWidth={1.75} />
              <p className="font-mono text-xs uppercase tracking-widest text-stardust">
                Total annual resubmittal cost
              </p>
              <p className="mt-2 bg-gradient-to-r from-bitcoin to-gold bg-clip-text font-heading text-4xl font-bold text-transparent">
                {currency(totalAnnualCost)}
              </p>
              <p className="mt-3 text-xs text-stardust">
                {Math.round(rejectedSubmittals).toLocaleString()} rejected submittals / year
              </p>
            </Card>

            <p className="text-center text-xs leading-relaxed text-stardust">
              Grounded, page-cited AI review catches these issues before submission —
              every dollar above is avoidable risk.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
