import { Link } from "react-router-dom";
import {
  ArrowRight,
  Menu,
  X,
  UploadCloud,
  Cpu,
  ScanSearch,
  ClipboardList,
} from "lucide-react";
import { Processor } from "../components/Processor";
import { useState } from "react";
import { Logo, Cards } from "../components/Shared";
import { paths } from "../utils/routes";
const links = (
  <>
    <a href="#features">Features</a>
    <a href="#steps">How it works</a>
  </>
);
export default function Home() {
  const [open, set] = useState(false);
  return (
    <div id="home">
      <header>
        <div className="wrap row justify-between">
          <Logo />
          <nav
            id="landing-nav"
            className={open ? "open" : ""}
            onClick={() => set(false)}
          >
            {links}
          </nav>
          <div className="row">
            <Link className="btn" to={paths.login}>
              Sign in
            </Link>
            <Link className="btn primary" to={paths.register}>
              Get started
            </Link>
            <button
              className="mobile"
              aria-label="Navigation"
              aria-controls="landing-nav"
              aria-expanded={open}
              onClick={() => set(!open)}
            >
              {open ? <X /> : <Menu />}
            </button>
          </div>
        </div>
      </header>
      <main>
        <div className="stage">
          <div className="wrap hero">
            <div className="copy">
              <h1>
                See beyond
                <br />
                the surface.
              </h1>
              <p>
                Check your content for signs
                <br /> of AI generation.
              </p>
              <Link className="btn primary" to="/detect/image">
                Start analysis <ArrowRight strokeWidth={2.5} />
              </Link>
            </div>
            <Processor animate />
          </div>
        </div>
        <section className="wrap" id="features">
          <h2>Detection modules</h2>
          <Cards />
        </section>
        <section className="wrap" id="steps">
          <h2>How It Works</h2>
          <p>All three tools run locally after you sign in.</p>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6 mt-8">
            {[UploadCloud, Cpu, ScanSearch, ClipboardList].map((Icon, i) => (
              <div key={i}>
                <Icon className="accent" />
                <h3>
                  0{i + 1} ·{" "}
                  {
                    [
                      "Choose a file or paste text",
                      "Run the local detector",
                      "Review scores and limitations",
                      "Revisit reports in History",
                    ][i]
                  }
                </h3>
              </div>
            ))}
          </div>
        </section>
        <section className="wrap" id="about">
          <h2>About VeriLens AI</h2>
          <p className="max-w-2xl">
            VeriLens checks for patterns associated with AI generation and
            manipulation. Models can disagree or make mistakes. A score alone
            cannot prove authenticity.
          </p>
        </section>
      </main>
      <footer className="wrap row flex-wrap">
        <Logo />
        {links}© {new Date().getFullYear()} VeriLens AI
      </footer>
    </div>
  );
}
