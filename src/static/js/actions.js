function newName() {
  let n = columns.length + 1;
  while (columns.some(c => c.name.toLowerCase() === "column " + n)) n++;
  return "Column " + n;
}

async function createColumn() {
  columns.push(await send("/columns", "POST", { name: newName() }));
}

async function saveCell(x, y, value) {
  const row = rows[y] ||= { data: {} };
  if (!row.id && value === "") return;
  const isNewColumn = x >= columns.length;      // typed in the "+" column
  while (x >= columns.length) await createColumn();
  const key = columns[x].id;
  let saved;
  try {
    saved = await send(row.id ? "/rows/" + row.id : "/rows", row.id ? "PUT" : "POST",
                       { data: { [key]: value }, month_first: monthFirst() });
  } catch (e) {
    setCell(x, y, show(row.data[key], columns[x]));      // put the old value back
    throw e;
  }
  row.id = saved.id;
  row.data = saved.data;
  if (columns[x].type === "date") setCell(x, y, show(row.data[key], columns[x]));
  if (isNewColumn) later(load);
}

// Ctrl+Z / Ctrl+Y change cells without "onchange", so save those cells here
function saveStep(step) {
  if (step?.action !== "setValue") return;
  for (const cell of step.records) {
    const x = Number(cell.x), y = Number(cell.y);
    later(() => saveCell(x, y, sheet.getValueFromCoords(x, y)));
  }
}

const move = (list, from, to) => {
  while (list.length <= Math.max(from, to)) list.push(undefined);
  list.splice(to, 0, ...list.splice(from, 1));
};

function rename(x) {
  const column = columns[x];
  if (!column) return;
  const name = prompt("Rename column", column.name);
  if (name) change("/columns/" + column.id, "PUT", { name });
}

const addColumn = () => later(async () => { await createColumn(); await load(); });

// ask first only if there is data to lose
async function remove(url, items, hasData, what) {
  if (!items.length) return;
  if (hasData && !await ask("Delete " + items.length + " " + what + "? There is data in it.", "Delete")) return;
  later(async () => {
    for (const item of items) await send(url + item.id, "DELETE");
    await load();
    sheet.resetSelection();                 // nothing stays selected after deleting
    selected = null;
    showDelete();
  });
}

function deleteRows() {
  const list = picked().rows;
  remove("/rows/", list, list.some(r => Object.values(r.data).some(filled)), "row(s)");
}

function deleteColumns() {
  const list = picked().columns;
  if (list.length === columns.length) return tell("Keep at least one column.");
  remove("/columns/", list, list.some(c => rows.some(r => r && filled(r.data[c.id]))), "column(s)");
}

// CSV file with the column names on the first line
function exportCSV() {
  if (sheet.edition) sheet.closeEditor(sheet.edition[0], true);
  later(async () => {                                   // after pending saves
    const lines = [columns.map(c => c.name)];
    sheet.getData(false, true).forEach(r => {
      const values = r.slice(0, columns.length);        // leave out the "+" column
      if (values.some(filled)) lines.push(values);
    });
    const csv = lines.map(l => l.map(v => `"${String(v ?? "").replaceAll('"', '""')}"`).join(",")).join("\r\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob(["\uFEFF" + csv], { type: "text/csv" }));
    link.download = "table.csv";
    link.click();
  });
}

// every 4 minutes, show other people's changes without reloading the page
function refresh() {
  later(async () => {
    if (sheet.edition || box.open || document.activeElement.matches("input, select")) return;
    if (JSON.stringify(await send("/table")) === lastTable) return;
    const keep = selected;
    await load();
    if (keep && keep.y2 < sheet.getData().length && keep.x2 <= columns.length)
      sheet.updateSelectionFromCoords(keep.x1, keep.y1, keep.x2, keep.y2);
  });
}
