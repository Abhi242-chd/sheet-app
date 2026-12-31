// Ctrl+Space = column, Shift+Space = row, F2 on a selected column = rename
function stop(e) { e.preventDefault(); e.stopImmediatePropagation(); }

// whole row or column selected: remove it. Otherwise: empty the cells.
async function pressDelete() {
  const p = picked();
  if (p.rows.length) return deleteRows();
  if (p.columns.length) return deleteColumns();
  const { x1, y1, x2, y2 } = selected;
  const cells = [];
  sheet.getData().slice(y1, y2 + 1).forEach((r, i) => {
    for (let x = x1; x <= x2; x++) if (filled(r[x])) cells.push([x, y1 + i]);
  });
  if (cells.length && await ask("Empty " + cells.length + " cell(s)? They have data in them.", "Empty"))
    cells.forEach(([x, y]) => sheet.setValueFromCoords(x, y, "", true));
}

function scrollToCell(x, y) {
  const cell = grid.querySelector(
    `.jss_worksheet tbody td[data-x="${x}"][data-y="${y}"]`
  );

  if (!cell) return;

  cell.scrollIntoView({
    block: "nearest",
    inline: "nearest"
  });
}



// Track where a Shift selection started so reversing direction works like Excel
let selAnchor = null;

function jump(direction, extend) {
  const data = sheet.getData();
  if (!data.length) return;

  const maxX = Math.max(0, columns.length - 1);
  const maxY = data.length - 1;
  let { x1, y1, x2, y2 } = selected;

  // If not extending, anchor is the current active cell; if extending, keep the original anchor
  if (!extend || !selAnchor) {
    selAnchor = { x: x1, y: y1 };
  }

  // Determine the moving edge ("head") based on which corner is opposite the anchor
  const headX = extend ? (x1 === selAnchor.x ? x2 : x1) : x1;
  const headY = extend ? (y1 === selAnchor.y ? y2 : y1) : y1;

  const dx = direction === "Right" ? 1 : direction === "Left" ? -1 : 0;
  const dy = direction === "Down"  ? 1 : direction === "Up"   ? -1 : 0;

  const hasVal = (x, y) => filled(data[y]?.[x]);
  const inBounds = (x, y) => x >= 0 && x <= maxX && y >= 0 && y <= maxY;

  let nx = headX;
  let ny = headY;

  // Step 1: Check the immediate next cell
  if (inBounds(nx + dx, ny + dy)) {
    const curFilled = hasVal(nx, ny);
    const nextFilled = hasVal(nx + dx, ny + dy);

    if (curFilled && nextFilled) {
      // Rule 1: Walk to the end of the current filled block
      while (inBounds(nx + dx, ny + dy) && hasVal(nx + dx, ny + dy)) {
        nx += dx;
        ny += dy;
      }
    } else {
      // Rule 2: Jump over empty cells until hitting a filled cell OR the edge
      nx += dx;
      ny += dy;
      while (inBounds(nx + dx, ny + dy) && !hasVal(nx, ny)) {
        nx += dx;
        ny += dy;
      }
    }
  }

    if (!extend) {
    selAnchor = { x: nx, y: ny };
    sheet.updateSelectionFromCoords(nx, ny, nx, ny);
  } else {
    sheet.updateSelectionFromCoords(
      Math.min(selAnchor.x, nx),
      Math.min(selAnchor.y, ny),
      Math.max(selAnchor.x, nx),
      Math.max(selAnchor.y, ny)
    );
  }

  // Keep the active cell visible
  scrollToCell(nx, ny);}
