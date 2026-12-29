import { createRoot } from "react-dom/client";
import { lazy, Suspense, useEffect } from "react";
import {
  BrowserRouter,
  Routes,
  Route,
  useLocation,
  Link,
} from "react-router-dom";
import { paths, modules, detect } from "./utils/routes";
import Home from "./pages/Home";
import { Auth } from "./pages/Auth";
import { Detect } from "./pages/Detect";
import { Settings } from "./layouts/AppLayout";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import "@fontsource-variable/inter/index.css";
import "@fontsource/anton/latin-400.css";
import "./style.css";
const Data = lazy(() => import("./pages/Data"));
const History = lazy(() =>
  import("./pages/Data").then((m) => ({ default: m.History })),
);
function App() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView();
    else window.scrollTo(0, 0);
  }, [pathname, hash]);
  return (
    <Suspense fallback={<p role="status">Loading workspace…</p>}>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path={paths.login} element={<Auth key="login" />} />
        <Route
          path={paths.register}
          element={<Auth register key="register" />}
        />
        <Route element={<ProtectedRoute />}>
          <Route path={paths.dashboard} element={<Data />} />
          <Route path={paths.analytics} element={<Data analytics />} />
          <Route path={paths.history} element={<History />} />
          <Route path={paths.settings} element={<Settings />} />
          {modules.map((m) => (
            <Route
              key={m.name}
              path={detect(m)}
              element={<Detect key={m.name} m={m} />}
            />
          ))}
        </Route>
        <Route
          path="*"
          element={<Link to="/">Page unavailable · Return home</Link>}
        />
      </Routes>
    </Suspense>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <AuthProvider>
      <App />
    </AuthProvider>
  </BrowserRouter>,
);
