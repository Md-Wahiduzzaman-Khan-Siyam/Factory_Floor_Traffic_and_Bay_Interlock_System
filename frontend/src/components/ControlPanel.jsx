import { useState } from "react";

const DIRECTIONS = ["NORTH", "SOUTH", "EAST", "WEST"];

export default function ControlPanel({
  junction,
  busy,
  onArrival,
  onCommand,
  onControllerStatus,
  onStressTest,
}) {
  const [direction, setDirection] = useState("NORTH");
  const [vehicleType, setVehicleType] = useState("TRUCK");
  const [delayMs, setDelayMs] = useState(500);
  const failSafe = junction.mode === "FAIL_SAFE";
  const operationalDisabled = busy || failSafe;

  return (
    <section className="panel control-panel" aria-label="Junction controls">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">OPERATOR ACTIONS</p>
          <h2>Control panel</h2>
        </div>
        <span className="panel-lock-label">
          {busy ? <><span className="spinner" /> REQUEST ACTIVE</> : "CONTROL READY"}
        </span>
      </div>

      {failSafe && (
        <div className="failsafe-note">
          <strong>Fail-safe active.</strong> Vehicle and manual commands are disabled.
          The last reported actual signals are preserved.
        </div>
      )}

      <div className="control-section">
        <div className="section-title">
          <span className="section-number">01</span>
          <div>
            <h3>Log vehicle arrival</h3>
            <p>Send a telemetry event to the selected approach.</p>
          </div>
        </div>
        <label className="field-label" htmlFor="arrival-direction">APPROACH</label>
        <select
          id="arrival-direction"
          value={direction}
          onChange={(event) => setDirection(event.target.value)}
          disabled={operationalDisabled}
        >
          {DIRECTIONS.map((item) => <option key={item}>{item}</option>)}
        </select>
        <label className="field-label" htmlFor="vehicle-type">VEHICLE CLASS</label>
        <select
          id="vehicle-type"
          value={vehicleType}
          onChange={(event) => setVehicleType(event.target.value)}
          disabled={operationalDisabled}
        >
          <option value="EMPLOYEE_VEHICLE">Employee vehicle</option>
          <option value="FORKLIFT">Forklift</option>
          <option value="TRUCK">Truck</option>
        </select>
        <div className="button-row">
          <button
            className="button button-primary"
            onClick={() => onArrival(direction, vehicleType)}
            disabled={operationalDisabled}
          >
            + Log arrival
          </button>
          <button
            className="button button-emergency"
            onClick={() => onArrival(direction, "EMERGENCY", true)}
            disabled={operationalDisabled}
          >
            Emergency
          </button>
        </div>
      </div>

      <div className="control-section">
        <div className="section-title">
          <span className="section-number">02</span>
          <div>
            <h3>Manual override</h3>
            <p>Request a protected green phase for one direction.</p>
          </div>
        </div>
        <label className="field-label" htmlFor="manual-direction">GREEN DIRECTION</label>
        <select
          id="manual-direction"
          value={direction}
          onChange={(event) => setDirection(event.target.value)}
          disabled={operationalDisabled}
        >
          {DIRECTIONS.map((item) => <option key={item}>{item}</option>)}
        </select>
        <div className="button-row">
          <button
            className="button button-primary"
            onClick={() => onCommand("MANUAL_GREEN_REQUEST", direction)}
            disabled={operationalDisabled}
          >
            Apply override
          </button>
          <button
            className="button button-secondary"
            onClick={() => onCommand("RETURN_TO_AUTOMATIC")}
            disabled={busy || failSafe}
          >
            Return to auto
          </button>
        </div>
      </div>

      <div className="control-section">
        <div className="section-title">
          <span className="section-number">03</span>
          <div>
            <h3>Controller simulation</h3>
            <p>Exercise acknowledgment and failure handling.</p>
          </div>
        </div>
        <div className="button-row controller-buttons">
          <button
            className="button button-success"
            onClick={() => onControllerStatus("ACK")}
            disabled={busy}
          >
            ACK
          </button>
          <button
            className="button button-warning"
            onClick={() => onControllerStatus("NACK")}
            disabled={busy}
          >
            NACK
          </button>
          <button
            className="button button-danger"
            onClick={() => onControllerStatus("OFFLINE")}
            disabled={busy}
          >
            OFFLINE
          </button>
        </div>
        <div className="delayed-ack-row">
          <label htmlFor="ack-delay">Delay (ms)</label>
          <input
            id="ack-delay"
            type="number"
            min="0"
            max="30000"
            value={delayMs}
            onChange={(event) => setDelayMs(Number(event.target.value))}
            disabled={busy}
          />
          <button
            className="button button-secondary"
            onClick={() => onControllerStatus("DELAYED_ACK", delayMs)}
            disabled={busy}
          >
            Delayed ACK
          </button>
        </div>
        <p className="field-hint">The adapter times out after 1,000 ms.</p>
      </div>

      <div className="stress-test">
        <div>
          <strong>Concurrency check</strong>
          <span>16 vehicles · concurrent arrivals and clears</span>
        </div>
        <button
          className="button button-stress"
          onClick={onStressTest}
          disabled={operationalDisabled}
        >
          Run stress test
        </button>
      </div>
    </section>
  );
}
