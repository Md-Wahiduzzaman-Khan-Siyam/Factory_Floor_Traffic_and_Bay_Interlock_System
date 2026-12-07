import { useState } from "react";

export default function JunctionSwitcher({
  junctions,
  selectedId,
  onSelect,
  onCreate,
  disabled,
}) {
  const [junctionId, setJunctionId] = useState("");
  const [name, setName] = useState("");

  const submit = async (event) => {
    event.preventDefault();
    const payload = {
      junction_id: junctionId.trim(),
      name: name.trim(),
    };
    const created = await onCreate(payload);
    if (created) {
      setJunctionId("");
      setName("");
    }
  };

  return (
    <div className="junction-switcher">
      <label className="field-label" htmlFor="junction-select">ACTIVE JUNCTION</label>
      <select
        id="junction-select"
        value={selectedId}
        onChange={(event) => onSelect(event.target.value)}
        disabled={disabled || junctions.length === 0}
      >
        {junctions.length === 0 && <option value="">No junctions available</option>}
        {junctions.map((junction) => (
          <option key={junction.junction_id} value={junction.junction_id}>
            {junction.name} · {junction.junction_id}
          </option>
        ))}
      </select>

      <details className="create-junction">
        <summary
          aria-disabled={disabled}
          onClick={(event) => {
            if (disabled) event.preventDefault();
          }}
        >
          + Add junction
        </summary>
        <form className="create-junction-form" onSubmit={submit}>
          <label>
            <span className="field-label">JUNCTION ID</span>
            <input
              value={junctionId}
              onChange={(event) => setJunctionId(event.target.value)}
              placeholder="e.g. bay-north-01"
              maxLength={128}
              required
              disabled={disabled}
            />
          </label>
          <label>
            <span className="field-label">DISPLAY NAME</span>
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="North loading bay"
              maxLength={128}
              required
              disabled={disabled}
            />
          </label>
          <button className="button button-primary button-small" disabled={disabled}>
            Create junction
          </button>
        </form>
      </details>
    </div>
  );
}
