const grid = document.getElementById("grid");

let sheet, columns, rows, selected = null;

let queue = Promise.resolve();

let lastTable = "";

let redrawing = false;                  // true while WE change a cell

const dateView = document.getElementById("dateView");

function setCell(x, y, value) {
  redrawing = true;
  sheet.setValueFromCoords(x, y, value, true);
  redrawing = false;
}          // do one save at a time

async function load() {
  const table = await send("/table");
  lastTable = JSON.stringify(table);
  ({ columns, rows } = table);
  const scroll = window.scrollY;
  if (sheet) jspreadsheet.destroy(grid);
  selected = null;
  showDelete();
  sheet = jspreadsheet(grid, {
    onchange: (s, cell, x, y, value) => { if (!redrawing) later(() => saveCell(Number(x), Number(y), value)); },
    onundo: (s, step) => saveStep(step),
    onredo: (s, step) => saveStep(step),
    // the grid added a column after "+": rebuild so "+" is last again
    oninsertcolumn: () => setTimeout(() => later(load)),
    onselection: (s, x1, y1, x2, y2) => { selected = { x1, y1, x2, y2 }; showDelete(); },
    contextMenu: () => false,
    onmoverow: (s, from, to) => {
      move(rows, Number(from), Number(to));
      change("/order", "PUT", { rows: rows.filter(r => r && r.id).map(r => r.id) });
    },
    onmovecolumn: (s, from, to) => {
      if (Math.max(from, to) >= columns.length) return later(load);
      move(columns, Number(from), Number(to));
      change("/order", "PUT", { columns: columns.map(c => c.id) });
    },
    worksheets: [{
      data: rows.map(r => columns.map(c => show(r.data[c.id], c))),
      columns: [...columns.map(c => ({ title: c.name, width: 160, align: c.align })), { title: "+", width: 60 }],
      minDimensions: [columns.length + 1, 1],   // only your rows
      columnSorting: false, rowDrag: true, columnDrag: true,
      allowInsertRow: true,        // so pasting many rows works allowDeleteRow: false, allowInsertColumn: false,
      allowDeleteColumn: false, allowRenameColumn: false
    }]
  })[0];
  grid.querySelectorAll("thead td[data-x]").forEach(td =>
    td.title = columns[td.dataset.x] ? "Double-click to rename. Drag to move." : "Add column");
  window.scrollTo(0, scroll);
}

// what is selected: whole rows, whole columns, or neither
function picked() {
  const result = { rows: [], columns: [] };
  if (!selected) return result;
  const { x1, y1, x2, y2 } = selected;
  if (x1 === 0 && x2 >= columns.length - 1) result.rows = rows.slice(y1, y2 + 1).filter(r => r && r.id);
  if (y1 === 0 && y2 === sheet.getData().length - 1) result.columns = columns.slice(x1, x2 + 1);
  return result;
}

function showDelete() {
  const p = picked();
  document.getElementById("deleteRow").hidden = !p.rows.length;
  document.getElementById("deleteColumn").hidden = !p.columns.length;
  // show the type of the column you are in, even if only one cell is selected
  const column = selected && selected.x1 === selected.x2 ? columns[selected.x1] : null;
  const type = document.getElementById("type");
  type.hidden = !column;
  if (column) type.value = column.type;
  document.getElementById("dateBox").hidden = column?.type !== "date";
  document.getElementById("align").hidden = !(selected && columns[selected.x1]);
}

function highlight(x) {
  sheet.updateSelectionFromCoords(x, 0, x, sheet.getData().length - 1);
}

const filled = value => value !== undefined && value !== null && value !== "";
