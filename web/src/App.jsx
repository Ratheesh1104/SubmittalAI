import { Nav } from "./components/Nav";
import { Hero } from "./components/Hero";
import { HowItWorks } from "./components/HowItWorks";
import { Demo } from "./components/Demo";
import { SavingsCalculator } from "./components/SavingsCalculator";
import { Pricing } from "./components/Pricing";
import { Footer } from "./components/Footer";

export default function App() {
  return (
    <div className="min-h-screen bg-void">
      <Nav />
      <main>
        <Hero />
        <HowItWorks />
        <Demo />
        <SavingsCalculator />
        <Pricing />
      </main>
      <Footer />
    </div>
  );
}
