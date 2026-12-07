const DIRECTIONS = [
  { key: "NORTH", label: "North", area: "north" },
  { key: "WEST", label: "West", area: "west" },
  { key: "EAST", label: "East", area: "east" },
  { key: "SOUTH", label: "South", area: "south" },
];

function SignalValue({ state, kind }) {
  const tone = state === "GREEN" ? "green" : state === "YELLOW" ? "yellow" : "red";
  return (
    <span className={`signal-value signal-value-${tone} signal-value-${kind}`}>
      <span className="signal-light" />
      {state.replace("_", " ")}
    </span>
  );
}

function DirectionCard({ direction, junction }) {
  const { key, label, area } = direction;
  return (
    <article className={`direction-card direction-card-${area}`}>
      <div className="direction-card-heading">
        <span className="direction-compass">{key.slice(0, 1)}</span>
        <span>{label}</span>
        <span className="queue-count">
          {junction.queues[key] ?? 0}<small> QUEUED</small>
        </span>
      </div>
      <div className="signal-comparison">
        <div>
          <span className="signal-label">DESIRED</span>
          <SignalValue state={junction.desired_signals[key]} kind="desired" />
        </div>
        <div>
          <span className="signal-label">ACTUAL</span>
          <SignalValue state={junction.actual_signals[key]} kind="actual" />
        </div>
      </div>
    </article>
  );
}

export default function IntersectionView({ junction, controllerStatus }) {
  return (
    <section className="panel intersection-panel" aria-label="Intersection status">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">LIVE INTERSECTION</p>
          <h2>{junction.name}</h2>
          <p className="subtle-copy">{junction.junction_id}</p>
        </div>
        <span className={`mode-badge mode-${junction.mode.toLowerCase()}`}>
          <span className="mode-indicator" />
          {junction.mode.replace("_", " ")}
        </span>
      </div>

      <div className="intersection-meta">
        <div>
          <span className="meta-label">CURRENT PHASE</span>
          <strong>{junction.phase.replace("_", " ")}</strong>
        </div>
        <div>
          <span className="meta-label">CONTROLLER</span>
          <strong className={`controller-state controller-${controllerStatus.toLowerCase()}`}>
            <span className="controller-indicator" />
            {controllerStatus.replace("_", " ")}
          </strong>
        </div>
      </div>

      <div className="intersection-map" aria-label="Signal state by direction">
        {DIRECTIONS.map((direction) => (
          <DirectionCard
            key={direction.key}
            direction={direction}
            junction={junction}
          />
        ))}
        <div className="road-crossing" aria-hidden="true">
          <span className="road-marking road-marking-horizontal" />
          <span className="road-marking road-marking-vertical" />
          <span className="crossing-center">INTERLOCK</span>
        </div>
      </div>
      <p className="legend">
        <span className="legend-dot legend-desired" /> Desired controller command
        <span className="legend-dot legend-actual" /> Reported actual state
      </p>
    </section>
  );
}
