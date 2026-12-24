import { SavedReport, type Detail, type Item } from "../components/SavedReport";
import { useEffect, useState, useRef } from "react";
import { Link } from "react-router-dom";
import { modules, paths } from "../utils/routes";
import { request } from "../services/api";
interface Page {
  items: Item[];
  total_pages: number;
  total: number;
}
export function History({ recent = false }) {
  const [params, set] = useState({
    search: "",
    modality: "",
    classification: "",
    start_date: "",
    end_date: "",
  });
  const [page, go] = useState(1),
    [data, show] = useState<Page>(),
    [error, fail] = useState(""),
    [detail, select] = useState<Detail>(),
    [revision, reload] = useState(0);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const c = new AbortController();
    const query = new URLSearchParams({
      page: String(page),
      page_size: recent ? "5" : "20",
    });
    Object.entries(params).forEach(([k, v]) => {
      if (v) query.set(k, v);
    });
    show(undefined);
    fail("");
    const timer = setTimeout(
      () =>
        request<Page>("/history?" + query, c.signal)
          .then((r) => {
            if (!c.signal.aborted) show(r.data);
          })
          .catch((e) => {
            if (!c.signal.aborted) fail(e.message);
          }),
      150,
    );
    return () => {
      c.abort();
      clearTimeout(timer);
    };
  }, [page, params, revision, recent]);
  function field(key: keyof typeof params) {
    return {
      value: params[key],
      onChange: (
        e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>,
      ) => {
        go(1);
        set({ ...params, [key]: e.target.value });
      },
    };
  }
  async function open(id: string) {
    try {
      const r = await request<Detail>("/history/" + id);
      select(r.data);
      dialog.current?.showModal();
    } catch (e) {
      fail((e as Error).message);
    }
  }
  async function remove(id: string) {
    if (!window.confirm("Delete this analysis and all associated findings?"))
      return;
    try {
      await request("/history/" + id, undefined, undefined, "DELETE");
      if (data?.items.length === 1 && page > 1) go(page - 1);
      reload((n) => n + 1);
    } catch (e) {
      fail((e as Error).message);
    }
  }
  return (
    <div className="panel stack">
      <div className="row justify-between">
        <h3>{recent ? "Recent analyses" : "Analysis History"}</h3>
        {recent && <Link to={paths.history}>View all →</Link>}
      </div>
      {!recent && (
        <div className="row flex-wrap">
          <input
            {...field("search")}
            aria-label="Search history"
            placeholder="Search filename"
          />
          <select {...field("modality")} aria-label="Modality">
            <option value="">All categories</option>
            {modules.map((m) => (
              <option key={m.name} value={m.name.toLowerCase()}>
                {m.name}
              </option>
            ))}
          </select>
          <select {...field("classification")} aria-label="Classification">
            <option value="">All results</option>
            {[
              "likely_authentic",
              "likely_ai_generated",
              "potentially_manipulated",
              "inconclusive",
              "analysis_failed",
            ].map((x) => (
              <option value={x} key={x}>
                {x.replaceAll("_", " ")}
              </option>
            ))}
          </select>
          <label>
            From (UTC) <input type="date" {...field("start_date")} />
          </label>
          <label>
            To (UTC) <input type="date" {...field("end_date")} />
          </label>
        </div>
      )}
      {error ? (
        <p role="alert">
          {error} <button onClick={() => reload((n) => n + 1)}>Retry</button>
        </p>
      ) : !data ? (
        <p>Loading history…</p>
      ) : !data.total ? (
        <div className="text-center py-8">
          {Object.values(params).some(Boolean) ? (
            <p>No matching analyses.</p>
          ) : (
            <>
              <h3>No analyses yet</h3>
              <p>
                Your analysis history will appear here once you perform your
                first scan.
              </p>
            </>
          )}
        </div>
      ) : (
        <>
          <div className="overflow-auto">
            <table>
              <thead>
                <tr>
                  {[
                    "Analysis ID",
                    "File name",
                    "Content type",
                    "Result",
                    "Date (UTC)",
                    "Actions",
                  ].map((t) => (
                    <th key={t}>{t}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.items.map((i) => (
                  <tr key={i.id}>
                    <td title={i.id}>{i.id.slice(0, 8)}</td>
                    <td>{i.original_filename ?? "—"}</td>
                    <td>{i.modality}</td>
                    <td>
                      {(i.classification ?? i.status).replaceAll("_", " ")}
                    </td>
                    <td>{new Date(i.created_at).toISOString().slice(0, 10)}</td>
                    <td>
                      <button onClick={() => open(i.id)}>Details</button>{" "}
                      {!recent && (
                        <button onClick={() => remove(i.id)}>Delete</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!recent && (
            <div className="row">
              <button disabled={page === 1} onClick={() => go(page - 1)}>
                Previous
              </button>
              {page} / {data.total_pages}
              <button
                disabled={page >= data.total_pages}
                onClick={() => go(page + 1)}
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
      <dialog ref={dialog} className="panel" onClose={() => select(undefined)}>
        <div className="row justify-between mb-4">
          <button onClick={() => window.print()}>Print / Save PDF</button>
          <button onClick={() => dialog.current?.close()}>Close</button>
        </div>
        {detail && <SavedReport detail={detail} />}
      </dialog>
    </div>
  );
}
