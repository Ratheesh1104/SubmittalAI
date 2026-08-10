export function Footer() {
  return (
    <footer className="border-t border-white/10 py-10">
      <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-6 font-mono text-xs text-stardust sm:flex-row">
        <p>
          Submittal<span className="text-bitcoin">AI</span> — demo build
        </p>
        <p>© {new Date().getFullYear()} SubmittalAI. Not affiliated with Bitcoin.</p>
      </div>
    </footer>
  );
}
