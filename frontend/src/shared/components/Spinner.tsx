type SpinnerProps = {
  label: string;
  size?: "small" | "large";
};

export function Spinner({ label, size = "small" }: SpinnerProps) {
  return <span className={`spinner spinner-${size}`} role="status" aria-label={label}><span aria-hidden="true" /></span>;
}
