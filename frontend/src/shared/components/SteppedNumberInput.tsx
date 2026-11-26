type SteppedNumberInputProps = {
  value: string;
  min: number;
  max?: number;
  step: number;
  label: string;
  onChange: (value: string) => void;
  placeholder?: string;
};

export function SteppedNumberInput({ value, min, max, step, label, onChange, placeholder }: SteppedNumberInputProps) {
  const adjust = (direction: -1 | 1) => {
    const current = value === "" ? min : Number(value);
    const precision = step.toString().split(".")[1]?.length ?? 0;
    const next = Number((current + direction * step).toFixed(precision));
    const bounded = Math.min(max ?? Infinity, Math.max(min, next));
    onChange(String(Number(bounded.toFixed(precision))));
  };

  return <div className="number-field">
    <input
      className="money-input"
      type="number"
      min={min}
      max={max}
      step="any"
      inputMode="decimal"
      aria-label={label}
      placeholder={placeholder}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      onKeyDown={(event) => {
        if (event.key === "ArrowUp" || event.key === "ArrowDown") {
          event.preventDefault();
          adjust(event.key === "ArrowUp" ? 1 : -1);
        }
      }}
    />
    <span className="number-stepper">
      <button type="button" aria-label={`Increase ${label}`} disabled={max !== undefined && Number(value) >= max} onClick={() => adjust(1)}>⌃</button>
      <button type="button" aria-label={`Decrease ${label}`} disabled={value === "" || Number(value) <= min} onClick={() => adjust(-1)}>⌄</button>
    </span>
  </div>;
}
