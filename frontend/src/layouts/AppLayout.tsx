import {
  Link,
  NavLink,
  Outlet,
  useLocation,
  useOutletContext,
} from "react-router-dom";
import { useState, useEffect } from "react";
import { health } from "../services/healthService";
import { PanelLeft, Sun, Moon, UserCircle, X } from "lucide-react";
import { navigation, paths } from "../utils/routes";
import { Logo } from "../components/Shared";
import { useAuth } from "../hooks/useAuth";
import * as account from "../services/userService";
interface Theme {
  theme: account.Theme;
  save: (t: account.Theme) => void;
  saving: boolean;
  light: boolean;
  switchTheme: () => void;
}
export function Settings() {
  const [connection, setConnection] = useState("Checking validation API…");
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      controller.abort();
      setConnection("Validation API timed out.");
    }, 6000);
    health(controller.signal)
      .then(({ data }) =>
        setConnection("Validation API connected · v" + data.version),
      )
      .catch(() => {
        if (!controller.signal.aborted)
          setConnection("Validation API unavailable.");
      })
      .finally(() => clearTimeout(timer));
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, []);
  const { theme, save, saving } = useOutletContext<Theme>();
  const { user, update, logout } = useAuth();
  const [message, say] = useState(""),
    [pending, busy] = useState(false);
  useEffect(() => {
    account
      .profile()
      .then((r) => update(r.data))
      .catch((e) => say(e.message));
  }, []);
  async function submit(e: React.FormEvent<HTMLFormElement>, password = false) {
    e.preventDefault();
    const form = e.currentTarget,
      data = new FormData(form);
    busy(true);
    say("");
    try {
      if (password) {
        const next = String(data.get("new"));
        if (
          Array.from(next).length < 12 ||
          Array.from(next).length > 128 ||
          !next.trim()
        )
          throw Error("Use 12–128 characters.");
        await account.changePassword(String(data.get("current")), next);
        form.reset();
        say("Password updated. Existing sessions expire normally.");
      } else {
        const response = await account.rename(String(data.get("name")).trim());
        update(response.data);
        say(response.message);
      }
    } catch (err) {
      say((err as Error).message);
    } finally {
      busy(false);
    }
  }
  return (
    <div className="panel stack">
      <h3>Profile</h3>
      <p>{user?.email}</p>
      <form className="row flex-wrap" onSubmit={(e) => submit(e)}>
        <label>
          Full name{" "}
          <input
            name="name"
            required
            maxLength={100}
            defaultValue={user?.full_name}
          />
        </label>
        <button className="btn" disabled={pending}>
          Save name
        </button>
      </form>
      <h3>Change password</h3>
      <form className="row flex-wrap" onSubmit={(e) => submit(e, true)}>
        <label>
          Current password{" "}
          <input
            type="password"
            autoComplete="current-password"
            name="current"
            required
          />
        </label>
        <label>
          New password{" "}
          <input
            type="password"
            autoComplete="new-password"
            name="new"
            required
          />
        </label>
        <button className="btn" disabled={pending}>
          Update password
        </button>
      </form>
      <div role="status">{message}</div>
      <h3>Workspace appearance</h3>
      <label>
        Theme{" "}
        <select
          disabled={saving}
          value={theme}
          onChange={(e) => save(e.target.value as account.Theme)}
        >
          <option value="system">System</option>
          <option value="dark">Dark</option>
          <option value="light">Light</option>
        </select>
      </label>
      <h3>Upload privacy</h3>
      <p>
        Analysis runs locally. Reports and uploaded filenames are saved in your
        history. Uploaded files and submitted text are discarded after
        processing.
      </p>
      <h3>Application</h3>
      <p>VeriLens AI · Local content analysis</p>
      <p role="status">{connection}</p>
      <button className="btn" onClick={logout}>
        Log out
      </button>
    </div>
  );
}
export default function AppLayout() {
  const { pathname } = useLocation();
  const { user, logout } = useAuth();
  const [theme, set] = useState<account.Theme>("system"),
    [saving, wait] = useState(true),
    [notice, say] = useState("");
  const media = window.matchMedia("(prefers-color-scheme: light)");
  const [system, change] = useState(media.matches);
  useEffect(() => {
    const listen = () => change(media.matches);
    media.addEventListener("change", listen);
    account
      .preferences()
      .then((r) => set(r.data.theme))
      .catch((e) => say(e.message))
      .finally(() => wait(false));
    return () => media.removeEventListener("change", listen);
  }, []);
  const light = theme === "system" ? system : theme === "light";
  async function save(t: account.Theme) {
    wait(true);
    say("");
    try {
      set((await account.preferences(t)).data.theme);
      say("Theme saved");
    } catch (error) {
      say((error as Error).message);
    } finally {
      wait(false);
    }
  }
  const [collapsed, collapse] = useState(false),
    [open, menu] = useState(false),
    [profile, toggle] = useState(false);
  const detecting = pathname.startsWith("/detect/");
  const title = detecting
    ? "New analysis"
    : navigation.find((n) => n.path === pathname)?.title;
  function switchTheme() {
    save(light ? "dark" : "light");
  }
  function close() {
    menu(false);
    toggle(false);
  }
  return (
    <div
      onKeyDown={(e) => {
        if (e.key === "Escape") close();
      }}
      className={
        "app " +
        (light ? "light " : "") +
        (collapsed ? "mini " : "") +
        (open ? "show" : "")
      }
    >
      {open && (
        <button
          className="shade"
          aria-label="Close navigation"
          onClick={close}
        />
      )}
      <aside>
        <div className="row justify-between">
          <Logo />
          <button className="mobile" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {navigation.map(({ path, title, icon: Icon }) => (
          <NavLink
            key={path}
            className={
              detecting && path.startsWith("/detect/") ? "active" : undefined
            }
            title={title}
            aria-label={title}
            to={path}
            onClick={close}
          >
            <Icon size={19} />
            <span>{title}</span>
          </NavLink>
        ))}
      </aside>
      <div className="min-w-0">
        <header className="row">
          <button
            aria-label="Toggle sidebar"
            onClick={() =>
              window.matchMedia("(max-width:900px)").matches
                ? menu(!open)
                : collapse(!collapsed)
            }
          >
            <PanelLeft />
          </button>
          <div className="grow min-w-0">
            <small>
              <Link to="/">Home</Link> /{" "}
              <Link to={paths.dashboard}>Workspace</Link>
            </small>
            <h1>{title}</h1>
          </div>
          <div className="identity">
            <strong>{user?.full_name}</strong>
            <small>{user?.email}</small>
          </div>
          <button
            disabled={saving}
            aria-label="Switch theme"
            onClick={switchTheme}
          >
            {light ? <Moon /> : <Sun />}
          </button>
          <button
            aria-label="Account menu"
            aria-expanded={profile}
            onClick={() => toggle(!profile)}
          >
            <UserCircle size={28} />
          </button>
          {profile && (
            <div className="panel stack profile" onClick={close}>
              <strong>{user?.full_name}</strong>
              <span>{user?.email}</span>
              <Link to={paths.settings}>Settings</Link>
              <button onClick={logout}>Log out</button>
            </div>
          )}
        </header>
        <main className="workspace">
          <div role="status">{notice}</div>
          <Outlet context={{ light, switchTheme, theme, save, saving }} />
        </main>
      </div>
    </div>
  );
}
