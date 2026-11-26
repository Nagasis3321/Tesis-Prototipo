import {
  Component,
  Input,
  OnChanges,
  SimpleChanges,
  computed,
  signal,
} from "@angular/core";
import { FormsModule } from "@angular/forms";
import {
  downloadCsv,
  downloadJson,
  downloadSimplePdf,
  openPrintHtml,
} from "../../utils/table-export";
import { DataTableAction, DataTableColumn, DataTableDensity, DataTableHeaderCell } from "./data-table.types";

@Component({
  selector: "app-data-table",
  standalone: true,
  imports: [FormsModule],
  templateUrl: "./data-table.component.html",
  styleUrl: "./data-table.component.css",
})
export class DataTableComponent<T extends object> implements OnChanges {
  @Input({ required: true }) columns: DataTableColumn<T>[] = [];
  @Input({ required: true }) rows: T[] = [];
  @Input() trackBy: (row: T, index: number) => string | number = (_r, i) => i;
  @Input() title = "";
  @Input() description = "";
  @Input() exportName = "tabla";
  @Input() actions: DataTableAction<T>[] = [];
  @Input() emptyNote = "Sin filas para mostrar.";
  @Input() detail: ((row: T) => string) | null = null;

  /** Inputs espejados en signals: los `computed` no trackean `@Input` planos. */
  private readonly columnsSig = signal<DataTableColumn<T>[]>([]);
  private readonly rowsSig = signal<T[]>([]);

  protected readonly query = signal("");
  protected readonly pageSize = signal(25);
  protected readonly page = signal(0);
  protected readonly density = signal<DataTableDensity>("comfortable");
  protected readonly sortId = signal<string>("");
  protected readonly sortDir = signal<"asc" | "desc">("asc");
  protected readonly columnOrder = signal<string[]>([]);
  protected readonly visible = signal<Record<string, boolean>>({});
  protected readonly columnsOpen = signal(false);
  protected readonly expanded = signal<Set<string>>(new Set());

  protected readonly pageSizeOptions = [10, 25, 50, 100, 0];

  ngOnChanges(changes: SimpleChanges): void {
    if (changes["columns"]) {
      this.columnsSig.set(this.columns ?? []);
      this.syncColumns();
    }
    if (changes["rows"]) {
      this.rowsSig.set(this.rows ?? []);
      this.page.set(0);
    }
  }

  protected readonly orderedColumns = computed(() => {
    const byId = new Map(this.columnsSig().map((c) => [c.id, c]));
    return this.columnOrder()
      .map((id) => byId.get(id))
      .filter((c): c is DataTableColumn<T> => !!c);
  });

  protected readonly visibleColumns = computed(() =>
    this.orderedColumns().filter((c) => this.visible()[c.id] !== false),
  );

  protected readonly headerPlan = computed(() => {
    const cols = this.visibleColumns();
    const top: DataTableHeaderCell<T>[] = [];
    const sub: DataTableHeaderCell<T>[] = [];
    let i = 0;
    while (i < cols.length) {
      const col = cols[i];
      if (!col.group) {
        top.push({
          id: col.id,
          label: col.label,
          hint: col.hint,
          colspan: 1,
          rowspan: 2,
          col,
        });
        i += 1;
        continue;
      }
      let j = i;
      while (j < cols.length && cols[j].group === col.group) {
        j += 1;
      }
      top.push({
        id: `g-${col.group}`,
        label: col.group,
        hint: col.hint,
        colspan: j - i,
        rowspan: 1,
      });
      for (let k = i; k < j; k++) {
        const leaf = cols[k];
        sub.push({
          id: leaf.id,
          label: leaf.label,
          hint: leaf.hint,
          colspan: 1,
          rowspan: 1,
          col: leaf,
        });
      }
      i = j;
    }
    return { top, sub, hasSub: sub.length > 0 };
  });

  protected readonly filtered = computed(() => {
    const q = this.query().trim().toLowerCase();
    let list = [...this.rowsSig()];
    if (q) {
      const cols = this.visibleColumns();
      list = list.filter((row) =>
        cols.some((c) => String(this.cell(c, row)).toLowerCase().includes(q)),
      );
    }
    const sid = this.sortId();
    const col = this.columnsSig().find((c) => c.id === sid);
    if (col) {
      const dir = this.sortDir() === "asc" ? 1 : -1;
      list.sort((a, b) => {
        const va = col.get(a);
        const vb = col.get(b);
        if (va == null && vb == null) {
          return 0;
        }
        if (va == null) {
          return 1;
        }
        if (vb == null) {
          return -1;
        }
        if (typeof va === "number" && typeof vb === "number") {
          return (va - vb) * dir;
        }
        return String(va).localeCompare(String(vb), "es", { numeric: true }) * dir;
      });
    }
    return list;
  });

  protected readonly pageCount = computed(() => {
    const size = this.pageSize();
    if (!size) {
      return 1;
    }
    return Math.max(1, Math.ceil(this.filtered().length / size));
  });

  protected readonly pageRows = computed(() => {
    const size = this.pageSize();
    const list = this.filtered();
    if (!size) {
      return list;
    }
    const p = Math.min(this.page(), this.pageCount() - 1);
    return list.slice(p * size, p * size + size);
  });

  protected readonly rangeLabel = computed(() => {
    const total = this.filtered().length;
    if (!total) {
      return "0 filas";
    }
    const size = this.pageSize();
    if (!size) {
      return `1–${total} de ${total}`;
    }
    const p = Math.min(this.page(), this.pageCount() - 1);
    const from = p * size + 1;
    const to = Math.min(total, from + size - 1);
    return `${from}–${to} de ${total}`;
  });

  cell(col: DataTableColumn<T>, row: T): string {
    const raw = col.get(row);
    if (col.format) {
      return col.format(raw, row);
    }
    if (raw == null || raw === "") {
      return "—";
    }
    if (typeof raw === "boolean") {
      return raw ? "Sí" : "No";
    }
    return String(raw);
  }

  cellTitle(col: DataTableColumn<T>, row: T): string {
    const value = this.cell(col, row);
    const methodId =
      col.id === "method" && row && typeof row === "object" && "methodId" in row
        ? String((row as { methodId?: unknown }).methodId ?? "").trim()
        : "";
    return [col.hint, methodId, value].filter((part) => !!part).join(" · ");
  }

  setQuery(v: string): void {
    this.query.set(v);
    this.page.set(0);
  }

  setPageSize(v: number | string): void {
    this.pageSize.set(Number(v));
    this.page.set(0);
  }

  setDensity(v: DataTableDensity): void {
    this.density.set(v);
  }

  toggleSort(col: DataTableColumn<T>): void {
    if (col.sortable === false) {
      return;
    }
    if (this.sortId() === col.id) {
      this.sortDir.set(this.sortDir() === "asc" ? "desc" : "asc");
    } else {
      this.sortId.set(col.id);
      this.sortDir.set("asc");
    }
  }

  toggleVisible(id: string): void {
    this.visible.update((m) => ({ ...m, [id]: m[id] === false }));
  }

  moveColumn(id: string, delta: -1 | 1): void {
    this.columnOrder.update((order) => {
      const i = order.indexOf(id);
      const j = i + delta;
      if (i < 0 || j < 0 || j >= order.length) {
        return order;
      }
      const next = [...order];
      [next[i], next[j]] = [next[j], next[i]];
      return next;
    });
  }

  prevPage(): void {
    this.page.update((p) => Math.max(0, p - 1));
  }

  nextPage(): void {
    this.page.update((p) => Math.min(this.pageCount() - 1, p + 1));
  }

  toggleExpand(row: T, index: number): void {
    const key = String(this.trackBy(row, index));
    this.expanded.update((set) => {
      const next = new Set(set);
      if (next.has(key)) {
        next.delete(key);
      } else {
        next.add(key);
      }
      return next;
    });
  }

  isExpanded(row: T, index: number): boolean {
    return this.expanded().has(String(this.trackBy(row, index)));
  }

  exportCsv(): void {
    const cols = this.visibleColumns();
    downloadCsv(
      `${this.exportName}.csv`,
      cols.map((c) => c.label),
      this.filtered().map((row) => cols.map((c) => this.cell(c, row))),
    );
  }

  exportJson(): void {
    const cols = this.visibleColumns();
    const data = this.filtered().map((row) => {
      const obj: Record<string, string> = {};
      for (const c of cols) {
        obj[c.id] = this.cell(c, row);
      }
      return obj;
    });
    downloadJson(`${this.exportName}.json`, {
      title: this.title || this.exportName,
      exportedAt: new Date().toISOString(),
      n: data.length,
      rows: data,
    });
  }

  exportPdf(): void {
    const cols = this.visibleColumns();
    const lines = this.filtered()
      .slice(0, 40)
      .map((row, i) => `${i + 1}. ` + cols.map((c) => `${c.label}=${this.cell(c, row)}`).join(" | "));
    downloadSimplePdf(
      `${this.exportName}.pdf`,
      this.title || this.exportName,
      [`Filas: ${this.filtered().length} · ${new Date().toLocaleString("es-AR")}`, ...lines],
    );
  }

  printView(): void {
    const cols = this.visibleColumns();
    const head = cols.map((c) => `<th>${escapeHtml(c.label)}</th>`).join("");
    const body = this.filtered()
      .map(
        (row) =>
          `<tr>${cols.map((c) => `<td>${escapeHtml(this.cell(c, row))}</td>`).join("")}</tr>`,
      )
      .join("");
    openPrintHtml(
      this.title || this.exportName,
      `<p class="meta">${this.filtered().length} filas · ${new Date().toLocaleString("es-AR")}</p>
      <table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`,
    );
  }

  private syncColumns(): void {
    const cols = this.columnsSig();
    const ids = cols.map((c) => c.id);
    const prev = this.columnOrder().filter((id) => ids.includes(id));
    const missing = ids.filter((id) => !prev.includes(id));
    this.columnOrder.set([...prev, ...missing]);
    const vis = { ...this.visible() };
    for (const c of cols) {
      if (vis[c.id] === undefined) {
        vis[c.id] = c.defaultVisible !== false;
      }
    }
    this.visible.set(vis);
  }
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
