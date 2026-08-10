import { Upload, ListChecks, ShieldCheck, FileOutput } from "lucide-react";

const STEPS = [
  {
    icon: Upload,
    title: "Upload spec + submittal",
    desc: "Drop in the project spec section and the contractor's submittal PDF.",
  },
  {
    icon: ListChecks,
    title: "AI extracts requirements",
    desc: "Every checkable requirement is pulled from the spec — numeric, material, and procedural.",
  },
  {
    icon: ShieldCheck,
    title: "Evidence is verified, not guessed",
    desc: "Each requirement is matched against real submittal text or table cells, then grounding is checked before any verdict is trusted.",
  },
  {
    icon: FileOutput,
    title: "Get a cited report",
    desc: "PASS / FAIL / NEEDS INFO per requirement, with the exact submittal page and quote behind it.",
  },
];

export function HowItWorks() {
  return (
    <section id="how" className="bg-matter py-24">
      <div className="mx-auto max-w-7xl px-6">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="font-heading text-2xl font-semibold md:text-4xl">
            How it works
          </h2>
          <p className="mt-4 text-stardust">
            Four steps from raw PDFs to a defensible compliance report.
          </p>
        </div>

        <div className="relative mx-auto mt-16 max-w-2xl md:max-w-none">
          <div className="absolute bottom-0 left-[19px] top-0 w-px bg-gradient-to-b from-bitcoin via-bitcoin/40 to-transparent md:left-1/2 md:-translate-x-1/2" />

          <ol className="space-y-10 md:space-y-16">
            {STEPS.map((step, i) => {
              const evenRow = i % 2 === 1;
              return (
                <li
                  key={step.title}
                  className="relative grid grid-cols-[40px_1fr] gap-6 md:grid-cols-2 md:items-center md:gap-12"
                >
                  <span
                    className="absolute left-0 top-0 z-10 flex h-10 w-10 items-center justify-center rounded-full border border-bitcoin/50 bg-void font-mono text-sm text-bitcoin shadow-glow-orange md:left-1/2 md:-translate-x-1/2"
                  >
                    {i + 1}
                  </span>

                  <div
                    className={
                      evenRow
                        ? "col-start-2 md:order-2 md:col-start-2 md:pl-12"
                        : "col-start-2 md:col-start-1 md:pr-12 md:text-right"
                    }
                  >
                    <div
                      className={`inline-flex items-center gap-2 ${
                        evenRow ? "" : "md:flex-row-reverse"
                      }`}
                    >
                      <step.icon className="h-4 w-4 text-bitcoin" strokeWidth={1.75} />
                      <h3 className="font-heading text-lg font-semibold">{step.title}</h3>
                    </div>
                    <p className="mt-2 text-sm leading-relaxed text-stardust">{step.desc}</p>
                  </div>
                  <div className={evenRow ? "hidden md:order-1 md:block" : "hidden md:block"} />
                </li>
              );
            })}
          </ol>
        </div>
      </div>
    </section>
  );
}
