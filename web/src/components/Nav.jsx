import { Button } from "./ui/Button";

const LINKS = [
  { href: "#how", label: "How it works" },
  { href: "#demo", label: "Live demo" },
  { href: "#savings", label: "Savings" },
  { href: "#pricing", label: "Pricing" },
];

function scrollTo(id) {
  document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
}

export function Nav() {
  return (
    <header className="sticky top-0 z-50 border-b border-white/10 bg-void/80 backdrop-blur-lg">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
        <a href="#top" className="font-heading text-xl font-bold">
          Submittal
          <span className="bg-gradient-to-r from-bitcoin to-gold bg-clip-text text-transparent">
            AI
          </span>
        </a>

        <nav className="hidden gap-8 font-mono text-xs uppercase tracking-widest text-stardust md:flex">
          {LINKS.map((l) => (
            <a key={l.href} href={l.href} className="transition-colors hover:text-white">
              {l.label}
            </a>
          ))}
        </nav>

        <Button size="sm" onClick={() => scrollTo("demo")}>
          Try demo
        </Button>
      </div>
    </header>
  );
}
