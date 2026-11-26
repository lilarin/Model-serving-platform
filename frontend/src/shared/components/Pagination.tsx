import { Select } from "./Select";

const pageSizeOptions = [10, 20, 50].map((value) => ({ value: String(value), label: String(value) }));

export function PageSizeSelect({ value, onChange }: { value: number; onChange: (value: number) => void }) {
  return <div className="page-size-select">
    <span>Rows per page</span>
    <Select
      value={String(value)}
      options={pageSizeOptions}
      onChange={(option) => onChange(Number(option))}
      label="Rows per page"
      className="page-size-control"
    />
  </div>;
}

export function PageControls({ page, total, limit, onPageChange, disabled = false }: { page: number; total: number; limit: number; onPageChange: (page: number) => void; disabled?: boolean }) {
  const pages = Math.ceil(total / limit);
  return <div className="page-controls"><span>{total ? `${(page - 1) * limit + 1}–${Math.min(page * limit, total)} of ${total}` : "0 records"}</span><div><button type="button" className="outline-button" disabled={disabled || page <= 1} onClick={() => onPageChange(page - 1)}>Previous</button><button type="button" className="outline-button" disabled={disabled || pages === 0 || page >= pages} onClick={() => onPageChange(page + 1)}>Next</button></div></div>;
}
