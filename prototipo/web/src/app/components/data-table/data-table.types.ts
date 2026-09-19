export type DataTableDensity = "compact" | "comfortable";

export interface DataTableColumn<T> {
  id: string;
  label: string;
  get: (row: T) => string | number | boolean | null | undefined;
  /** Default true */
  defaultVisible?: boolean;
  sortable?: boolean;
  align?: "left" | "right";
  /** Optional custom cell text (defaults to String(get(row))) */
  format?: (value: string | number | boolean | null | undefined, row: T) => string;
  /** Grouped header (e.g. Likert with utilidad + completitud). */
  group?: string;
  /** Tooltip on header and cells. */
  hint?: string;
}

export interface DataTableAction<T> {
  label: string;
  run: (row: T) => void;
  danger?: boolean;
}

export interface DataTableHeaderCell<T> {
  id: string;
  label: string;
  hint?: string;
  colspan: number;
  rowspan: number;
  col?: DataTableColumn<T>;
}
