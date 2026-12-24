import { Link } from "react-router-dom";
import {
  ArrowRight,
  ScanFace,
  Menu,
  X,
  ShieldCheck,
  Layers,
  UploadCloud,
  Cpu,
  ScanSearch,
  ClipboardList,
} from "lucide-react";
import { useState } from "react";
import { Logo, Cards } from "../components/Shared";
import { paths } from "../utils/routes";
const links = (
  <>
    <a href="#home">Home</a>
    <a href="#features">Features</a>
    <a href="#steps">How It Works</a>
    <a href="#about">About</a>
  </>
);
export default function Home() {
  const [open, set] = useState(false);
  return (
    <div id="home">
      <header>
        <div className="wrap row justify-between">
          <Logo />
          <nav className={open ? "open" : ""} onClick={() => set(false)}>
            {links}
          </nav>
          <div className="row">
            <Link to={paths.login}>Sign In</Link>
            <Link className="btn primary" to={paths.register}>
              Get Started <ArrowRight size={16} />
            </Link>
            <button
              className="mobile"
              aria-label="Navigation"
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
              <span className="badge">
                <ShieldCheck size={16} /> Multimodal Deepfake Detection
              </span>
              <h1>
                See Beyond
                <br />
                <em>the Surface.</em>
              </h1>
              <p>
                Analyze images, videos, audio, text and documents for signs of
                AI generation and digital manipulation.
              </p>
              <div className="row flex-wrap">
                <Link className="btn primary" to={paths.dashboard}>
                  Start Analysis <ArrowRight size={18} />
                </Link>
                <a className="btn" href="#features">
                  <Layers size={17} />
                  Explore Detection Modules
                </a>
              </div>
            </div>
            <div
              className="portrait"
              aria-label="Illustration of a facial scan"
            >
              <div className="frame">
                <i />
                <i />
                <i />
                <i />
                <div className="laser" />
              </div>
              <span className="hud">
                <ScanFace size={18} /> FACIAL MAPPING
              </span>
              <span className="hud bottom">
                <b /> SCAN PREVIEW
              </span>
            </div>
          </div>
        </div>
        <section className="wrap" id="features">
          <div className="kicker">Capabilities</div>
          <h2>Detection Modules</h2>
          <Cards />
        </section>
        <section className="wrap" id="steps">
          <h2>How It Works</h2>
          <p>
            All six analysis tools run locally after sign-in.
          </p>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6 mt-8">
            {[UploadCloud, Cpu, ScanSearch, ClipboardList].map((Icon, i) => (
              <div key={i}>
                <Icon className="accent" />
                <h3>
                  0{i + 1} ·{" "}
                  {
                    [
                      "Upload digital content",
                      "AI-powered analysis",
                      "Review detection findings",
                      "Access the detailed report",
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
            VeriLens is an AI-assisted digital content analysis platform
            designed to help people identify potentially suspicious content.
            Automated detection is probabilistic and cannot guarantee
            authenticity.
          </p>
        </section>
      </main>
      <footer className="wrap row flex-wrap">
        <Logo />
        {links}
        © {new Date().getFullYear()} VeriLens
        AI
      </footer>
    </div>
  );
}
