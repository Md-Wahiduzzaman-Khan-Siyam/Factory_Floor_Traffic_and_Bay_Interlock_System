import { useMemo, useState } from "react";

const DIRECTIONS = ["NORTH", "SOUTH", "EAST", "WEST"];
const MODES = ["AUTOMATIC", "MANUAL", "EMERGENCY", "DEGRADED", "FAIL_SAFE"];

function formatAction(action) {
  return action.replaceAll("_", " ");
}

export default function AuditLog({ entries }) {
  const [actionFilter, setActionFilter] = useState("");
  const [directionFilter, setDirectionFilter] = useState("");
  const [modeFilter, setModeFilter] = useState("");
  const actions = useMemo(
    () => [...new Set(entries.map((entry) => entry.action))].sort(),
    [entries],
  );
  const filteredEntries = entries.filter((entry) => (
    (!actionFilter || entry.action === actionFilter)
    && (!directionFilter || entry.details?.direction === directionFilter)
    && (!modeFilter || entry.details?.mode === modeFilter)
  ));

  return (
    <section className="panel audit-panel" aria-label="Audit history">
      <div className="panel-heading audit-heading">
        <div>
          <p className="eyebrow">EVENT TRACE</p>
          <h2>Audit log <span className="entry-count">{filteredEntries.length}</span></h2>
        </div>
        <div className="audit-filters">
          <label>
            <span className="sr-only">Filter by action</span>
            <select
              value={actionFilter}
              onChange={(event) => setActionFilter(event.target.value)}
            >
              <option value="">All actions</option>
              {actions.map((action) => (
                <option key={action} value={action}>{formatAction(action)}</option>
              ))}
            </select>
          </label>
          <label>
            <span className="sr-only">Filter by direction</span>
            <select
              value={directionFilter}
              onChange={(event) => setDirectionFilter(event.target.value)}
            >
              <option value="">All directions</option>
              {DIRECTIONS.map((direction) => (
                <option key={direction} value={direction}>{direction}</option>
              ))}
            </select>
          </label>
          <label>
            <span className="sr-only">Filter by mode</span>
            <select
              value={modeFilter}
              onChange={(event) => setModeFilter(event.target.value)}
            >
              <option value="">All modes</option>
              {MODES.map((mode) => (
                <option key={mode} value={mode}>{formatAction(mode)}</option>
              ))}
            </select>
          </label>
        </div>
      </div>

      <div className="audit-table-wrap">
        <table className="audit-table">
          <thead>
            <tr>
              <th>TIME</th>
              <th>EVENT</th>
              <th>DIRECTION</th>
              <th>MODE</th>
              <th>DETAILS</th>
            </tr>
          </thead>
          <tbody>
            {filteredEntries.map((entry) => (
              <tr key={entry.entry_id}>
                <td className="audit-time">
                  {new Date(entry.occurred_at).toLocaleTimeString()}
                </td>
                <td><span className="audit-action">{formatAction(entry.action)}</span></td>
                <td>{entry.details?.direction ?? "—"}</td>
                <td>{entry.details?.mode ?? "—"}</td>
                <td className="audit-details">
                  {Object.entries(entry.details ?? {})
                    .filter(([key]) => !["direction", "mode"].includes(key))
                    .map(([key, value]) => `${key.replaceAll("_", " ")}: ${value}`)
                    .join(" · ") || "—"}
                </td>
              </tr>
            ))}
            {filteredEntries.length === 0 && (
              <tr>
                <td className="audit-empty" colSpan="5">No audit entries match these filters.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
