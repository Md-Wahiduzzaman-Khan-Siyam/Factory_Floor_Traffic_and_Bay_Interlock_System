import { useCallback, useEffect, useRef, useState } from "react";
import AuditLog from "./components/AuditLog";
import ControlPanel from "./components/ControlPanel";
import ErrorBanner from "./components/ErrorBanner";
import IntersectionView from "./components/IntersectionView";
import JunctionSwitcher from "./components/JunctionSwitcher";
import "./index.css";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const DIRECTIONS = ["NORTH", "EAST", "SOUTH", "WEST"];

function createId() {
  return globalThis.crypto?.randomUUID?.()
    ?? `evt-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export default function App() {
  const [junctions, setJunctions] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [junction, setJunction] = useState(null);
  const [auditEntries, setAuditEntries] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [connectionState, setConnectionState] = useState("CONNECTING");
  const selectedIdRef = useRef("");
  const pollingRef = useRef(false);

  useEffect(() => {
    selectedIdRef.current = selectedId;
  }, [selectedId]);

  const request = useCallback(async (path, options = {}) => {
    let response;
    try {
      response = await fetch(`${API_BASE_URL}${path}`, {
        ...options,
        headers: {
          ...(options.body ? { "Content-Type": "application/json" } : {}),
          ...options.headers,
        },
      });
    } catch {
      throw new Error("Cannot reach the traffic API. Check that the backend is running.");
    }

    const body = await response.json().catch(() => null);
    if (!response.ok) {
      const detail = body?.detail;
      throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status}).`);
    }
    return body;
  }, []);

  const refresh = useCallback(async () => {
    if (pollingRef.current) return;
    pollingRef.current = true;
    try {
      const list = await request("/api/junctions");
      setJunctions(list);
      setConnectionState("LIVE");

      const selectedExists = list.some(
        (item) => item.junction_id === selectedIdRef.current,
      );
      const activeId = selectedExists
        ? selectedIdRef.current
        : list[0]?.junction_id ?? "";
      if (activeId !== selectedIdRef.current) {
        selectedIdRef.current = activeId;
        setSelectedId(activeId);
      }
      if (!activeId) {
        setJunction(null);
        setAuditEntries([]);
        setLastUpdated(new Date());
        setError("");
        return;
      }

      const [current, history] = await Promise.all([
        request(`/api/junctions/${encodeURIComponent(activeId)}`),
        request(`/api/junctions/${encodeURIComponent(activeId)}/history`),
      ]);
      setJunction(current);
      setAuditEntries(history);
      setLastUpdated(new Date());
      setError("");
    } catch (requestError) {
      setConnectionState("OFFLINE");
      setError(requestError.message || "Unable to refresh the operator console.");
    } finally {
      pollingRef.current = false;
    }
  }, [request]);

  useEffect(() => {
    void refresh();
    const intervalId = window.setInterval(() => void refresh(), 1000);
    return () => window.clearInterval(intervalId);
  }, [refresh]);

  const runAction = useCallback(async (action) => {
    setBusy(true);
    setError("");
    try {
      await action();
      await refresh();
      return true;
    } catch (requestError) {
      setError(requestError.message || "The request could not be completed.");
      return false;
    } finally {
      setBusy(false);
    }
  }, [refresh]);

  const createJunction = (payload) => runAction(async () => {
    await request("/api/junctions", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    selectedIdRef.current = payload.junction_id;
    setSelectedId(payload.junction_id);
  });

  const sendArrival = (direction, vehicleType, emergency = false) => {
    if (!selectedId) return;
    return runAction(() => request("/api/telemetry/events", {
      method: "POST",
      body: JSON.stringify({
        event_id: createId(),
        junction_id: selectedId,
        vehicle_id: createId(),
        vehicle_type: emergency ? "EMERGENCY" : vehicleType,
        direction,
        event_type: "VEHICLE_ARRIVED",
        sequence_no: 1,
        timestamp: new Date().toISOString(),
      }),
    }));
  };

  const sendCommand = (commandType, direction) => {
    if (!selectedId) return;
    return runAction(() => request(
      `/api/junctions/${encodeURIComponent(selectedId)}/commands`,
      {
        method: "POST",
        body: JSON.stringify({
          command_type: commandType,
          direction,
          command_id: createId(),
        }),
      },
    ));
  };

  const sendControllerStatus = (status, delayMs = 0) => {
    if (!selectedId) return;
    return runAction(() => request("/api/controller/ack", {
      method: "POST",
      body: JSON.stringify({
        junction_id: selectedId,
        status,
        delay_ms: delayMs,
      }),
    }));
  };

  const runStressTest = () => {
    if (!selectedId) return;
    return runAction(async () => {
      const vehicles = Array.from({ length: 16 }, (_, index) => ({
        vehicleId: createId(),
        direction: DIRECTIONS[index % DIRECTIONS.length],
        eventId: createId(),
      }));
      const sendEvent = (vehicle, eventType, sequenceNo) => request(
        "/api/telemetry/events",
        {
          method: "POST",
          body: JSON.stringify({
            event_id: sequenceNo === 1 ? vehicle.eventId : createId(),
            junction_id: selectedId,
            vehicle_id: vehicle.vehicleId,
            vehicle_type: "FORKLIFT",
            direction: vehicle.direction,
            event_type: eventType,
            sequence_no: sequenceNo,
            timestamp: new Date().toISOString(),
          }),
        },
      );

      const arrivals = await Promise.allSettled(
        vehicles.map((vehicle) => sendEvent(vehicle, "VEHICLE_ARRIVED", 1)),
      );
      const departures = await Promise.allSettled(
        vehicles.map((vehicle) => sendEvent(vehicle, "VEHICLE_CLEARED", 2)),
      );
      const failed = [...arrivals, ...departures].find(
        (result) => result.status === "rejected",
      );
      if (failed) throw failed.reason;
    });
  };

  const latestControllerEntry = auditEntries.find(
    (entry) => entry.action.startsWith("CONTROLLER_"),
  );
  const controllerStatus = latestControllerEntry
    ? latestControllerEntry.action.replace("CONTROLLER_", "")
    : "NOT REPORTED";

  return (
    <main className="console-shell">
      <header className="topbar">
        <div className="brand-lockup">
          <div className="brand-mark" aria-hidden="true">F</div>
          <div>
            <p className="eyebrow">FACTORY FLOOR SYSTEMS</p>
            <h1>Traffic &amp; Bay Interlock</h1>
          </div>
        </div>
        <div
          className={`live-indicator live-indicator-${connectionState.toLowerCase()}`}
          aria-live="polite"
        >
          <span className="live-dot" />
          <span>{connectionState === "LIVE" ? "LIVE MONITORING" : connectionState}</span>
          <span className="live-divider" />
          <span>{lastUpdated ? `Updated ${lastUpdated.toLocaleTimeString()}` : "Connecting…"}</span>
        </div>
      </header>

      {error && (
        <ErrorBanner
          message={error}
          onDismiss={() => setError("")}
          disabled={busy}
        />
      )}

      <section className="console-toolbar" aria-label="Junction selection">
        <div>
          <p className="eyebrow">OPERATIONS CONSOLE</p>
          <h2>Junction overview</h2>
        </div>
        <JunctionSwitcher
          junctions={junctions}
          selectedId={selectedId}
          onSelect={setSelectedId}
          onCreate={createJunction}
          disabled={busy}
        />
      </section>

      {junction ? (
        <>
          <div className="dashboard-grid">
            <IntersectionView
              junction={junction}
              controllerStatus={controllerStatus}
            />
            <ControlPanel
              junction={junction}
              busy={busy}
              onArrival={sendArrival}
              onCommand={sendCommand}
              onControllerStatus={sendControllerStatus}
              onStressTest={runStressTest}
            />
          </div>
          <AuditLog entries={auditEntries} />
        </>
      ) : (
        <section className="empty-state panel">
          <div className="empty-icon" aria-hidden="true">+</div>
          <h2>No junction selected</h2>
          <p>Create a junction above to start monitoring signals, queues, and controller activity.</p>
        </section>
      )}

      <footer className="console-footer">
        <span>INTERLOCK CONTROL · OPERATOR VIEW</span>
        <span>Refresh interval 1 second</span>
      </footer>
    </main>
  );
}
