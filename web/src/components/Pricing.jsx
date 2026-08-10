import { Check } from "lucide-react";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";
import { cn } from "../lib/cn";

const PLANS = [
  {
    id: "starter",
    name: "Starter",
    price: "Free",
    period: "for the demo",
    desc: "Run your own spec + submittal through the reviewer.",
    features: ["1 spec + 1 submittal", "Page-cited PASS/FAIL report", "CSV / XLSX export"],
    cta: "Start free",
    popular: false,
  },
  {
    id: "team",
    name: "Team",
    price: "Contact us",
    period: "per project",
    desc: "For contractors reviewing submittals every week.",
    features: [
      "Unlimited specs + submittals",
      "Table-aware extraction",
      "Citation verification",
      "Priority support",
    ],
    cta: "Talk to sales",
    popular: true,
  },
  {
    id: "enterprise",
    name: "Enterprise",
    price: "Custom",
    period: "",
    desc: "Multi-project rollout with audit trail and SSO.",
    features: ["Run provenance / audit trail", "SSO + role-based access", "Dedicated onboarding"],
    cta: "Contact sales",
    popular: false,
  },
];

// ponytail: payment isn't wired up yet — this is the one seam to swap for a
// real checkout call (Stripe, etc.) later. Everything above just calls this.
function handleSelectPlan(planId) {
  window.location.href = `mailto:sales@submittalai.dev?subject=${encodeURIComponent(
    `Interested in the ${planId} plan`
  )}`;
}

export function Pricing() {
  return (
    <section id="pricing" className="py-24">
      <div className="mx-auto max-w-7xl px-6">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="font-heading text-2xl font-semibold md:text-4xl">Pricing</h2>
          <p className="mt-4 text-stardust">
            Demo pricing — billing isn't connected yet, every button below just emails sales.
          </p>
        </div>

        <div className="mt-14 grid gap-8 md:grid-cols-3">
          {PLANS.map((plan) => (
            <Card
              key={plan.id}
              interactive={false}
              className={cn(
                "flex flex-col p-8",
                plan.popular
                  ? "scale-105 border-bitcoin shadow-[0_0_40px_-10px_rgba(247,147,26,0.15)]"
                  : "opacity-80 transition-opacity hover:opacity-100"
              )}
            >
              {plan.popular && (
                <span className="mb-4 w-fit rounded-full bg-gradient-to-r from-burnt to-bitcoin px-3 py-1 font-mono text-[10px] uppercase tracking-widest text-white">
                  Most popular
                </span>
              )}
              <h3 className="font-heading text-2xl font-semibold">{plan.name}</h3>
              <p className="mt-1 text-sm text-stardust">{plan.desc}</p>

              <div className="mt-6 flex items-baseline gap-2">
                <span className="font-heading text-3xl font-bold">{plan.price}</span>
                {plan.period && <span className="text-xs text-stardust">{plan.period}</span>}
              </div>

              <ul className="mt-6 flex-1 space-y-3 text-sm">
                {plan.features.map((f) => (
                  <li key={f} className="flex items-start gap-2">
                    <Check className="mt-0.5 h-4 w-4 shrink-0 text-bitcoin" strokeWidth={2} />
                    <span className="text-stardust">{f}</span>
                  </li>
                ))}
              </ul>

              <Button
                className="mt-8"
                variant={plan.popular ? "primary" : "outline"}
                onClick={() => handleSelectPlan(plan.id)}
              >
                {plan.cta}
              </Button>
            </Card>
          ))}
        </div>
      </div>
    </section>
  );
}
