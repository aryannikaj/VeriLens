import { Processor } from "../components/Processor";
import { useState } from "react";
import { useAuth } from "../hooks/useAuth";
import { registerAccount } from "../services/authService";
import { Link, useNavigate, useLocation, Navigate } from "react-router-dom";
import { Eye, EyeOff } from "lucide-react";
import { Logo } from "../components/Shared";
import { paths } from "../utils/routes";
export function Auth({ register = false }) {
  const [show, toggle] = useState(false),
    [errors, set] = useState<Record<string, string>>({}),
    [notice, say] = useState("");
  const navigate = useNavigate(),
    location = useLocation();
  const { login, user, expired } = useAuth();
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to={paths.dashboard} replace />;
  const title = register ? "Create Account" : "Sign In";
  return (
    <main className="auth-page">
      <Processor />
      <form
        className="panel stack w-full max-w-md"
        noValidate
        onSubmit={async (e) => {
          e.preventDefault();
          const data = new FormData(e.currentTarget);
          const get = (name: string) => String(data.get(name) || "");
          const bad: Record<string, string> = {};
          if (
            register &&
            (!get("Full name").trim() ||
              Array.from(get("Full name").trim()).length > 100)
          )
            bad["Full name"] = "Enter a name of 1–100 characters.";
          if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(get("Email")))
            bad.Email = "Enter a valid email.";
          if (
            !get("Password").trim() ||
            Array.from(get("Password")).length > 128 ||
            (register && Array.from(get("Password")).length < 12)
          )
            bad.Password = "Use 12–128 characters.";
          if (register && get("Confirm password") !== get("Password"))
            bad["Confirm password"] = "Passwords must match.";
          set(bad);
          say("");
          if (Object.keys(bad).length) return;
          setBusy(true);
          try {
            const email = get("Email").trim(),
              password = get("Password");
            if (register) {
              await registerAccount(get("Full name").trim(), email, password);
              navigate(paths.login, {
                replace: true,
                state: { created: true },
              });
            } else {
              await login(email, password);
              navigate(paths.dashboard, { replace: true });
            }
          } catch (error) {
            say((error as Error).message);
          } finally {
            setBusy(false);
          }
        }}
      >
        <Logo />
        <h2>{title}</h2>
        {expired && !register && (
          <p role="alert">
            Your session expired or is no longer valid. Sign in again.
          </p>
        )}
        <p>
          {register
            ? "Use a password with 12–128 characters."
            : location.state?.created
              ? "Account created. Sign in to continue."
              : "Sign in to your private workspace. Refreshing ends this session."}
        </p>
        {(register
          ? ["Full name", "Email", "Password", "Confirm password"]
          : ["Email", "Password"]
        ).map((name) => {
          const pass = name.toLowerCase().includes("password"),
            id = name.replace(" ", "-");
          return (
            <div key={name}>
              <label htmlFor={id}>{name}</label>
              <div className="row mt-2">
                <input
                  className="w-full"
                  id={id}
                  name={name}
                  aria-invalid={!!errors[name]}
                  aria-describedby={id + "-error"}
                  autoComplete={
                    pass
                      ? register
                        ? "new-password"
                        : "current-password"
                      : name === "Email"
                        ? "email"
                        : "name"
                  }
                  type={
                    pass && !show
                      ? "password"
                      : name === "Email"
                        ? "email"
                        : "text"
                  }
                />
                {name === "Password" && (
                  <button
                    type="button"
                    aria-label={show ? "Hide password" : "Show password"}
                    onClick={() => toggle(!show)}
                  >
                    {show ? <EyeOff /> : <Eye />}
                  </button>
                )}
              </div>
              <span role="alert" className="error" id={id + "-error"}>
                {errors[name]}
              </span>
            </div>
          );
        })}
        <button disabled={busy} className="btn primary">
          {busy ? "Please wait…" : title}
        </button>
        <span role="status">{notice}</span>
        <Link className="accent" to={register ? paths.login : paths.register}>
          {register
            ? "Already registered? Sign In"
            : "New here? Create Account"}
        </Link>
      </form>
    </main>
  );
}
