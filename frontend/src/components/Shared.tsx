import { Link } from "react-router-dom";
import { ArrowUpRight } from "lucide-react";
import { detect, modules } from "../utils/routes";
export function Logo() {
  return (
    <Link className="logo" to="/" aria-label="VeriLens AI home">
      <svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true">
        <circle cx="20" cy="20" r="19" fill="#ff7300" />
        {Array.from({ length: 6 }, (_, i) => (
          <path
            key={i}
            transform={`rotate(${60 * i} 20 20)`}
            stroke="var(--bg)"
            strokeWidth="1.1"
            d="M2.55 12.5 H24.33"
          />
        ))}
      </svg>
      <span>VeriLens AI</span>
    </Link>
  );
}
export function Cards() {
  return (
    <div className="cards">
      {modules.map(({ icon: Icon, ...m }, i) => (
        <Link key={m.name} to={detect(modules[i])} className="panel card">
          <div className="row justify-between">
            <i>
              <Icon />
            </i>
            <ArrowUpRight size={19} />
          </div>
          <h3>{m.name} Detection</h3>
          <p>{m.description}</p>
          <small>{m.formats.split(" ").join(m.mb ? " · " : " ")}</small>
        </Link>
      ))}
    </div>
  );
}
