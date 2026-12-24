import { Link } from "react-router-dom";
import { ArrowUpRight } from "lucide-react";
import { detect, modules } from "../utils/routes";
export function Logo() {
  return (
    <Link className="logo" to="/" aria-label="VeriLens AI home">
      <svg
        width="38"
        height="38"
        viewBox="0 0 40 40"
        fill="none"
        strokeWidth="3.6"
        strokeLinecap="round"
      >
        <circle cx="18" cy="18" r="14" stroke="#397aff" />
        <path d="M28 28L37 37" stroke="#397aff" />
        <path d="M11 18l5 5 10-11" stroke="#48ddff" />
      </svg>
      <span>
        VeriLens <b>AI</b>
      </span>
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
