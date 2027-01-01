import { sportKeys, sports } from "../../services/sports";

function SportSelect({ name, value, onChange }) {
  return (
    <select
      name={name}
      className="input"
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      {sportKeys.map((key) => (
        <option key={key} value={key}>
          {sports[key].name}
        </option>
      ))}
    </select>
  );
}

export default SportSelect;
