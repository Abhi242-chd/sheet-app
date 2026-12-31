let format = "DD-MM-YYYY";

try { format = fixFormat(localStorage.getItem("dateView") || format); } catch {}

dateView.value = format;

grid.addEventListener("dblclick", e => {
  const header = e.target.closest("thead td[data-x]");
  if (header) rename(Number(header.dataset.x));
});

grid.addEventListener("click", e => {          // the "+" header
  const header = e.target.closest("thead td[data-x]");
  if (header && Number(header.dataset.x) === columns.length) addColumn();
});

document.addEventListener("keydown", e => {
  if (box.open) return e.stopImmediatePropagation();    // the warning box has the keyboard
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
    e.preventDefault();                 // our export, not the grid's or the browser's
    e.stopImmediatePropagation();
    return exportCSV();
  }
  if (e.target.closest("input, select")) {          // keep the grid out of these boxes
    e.stopImmediatePropagation();
    if (e.key === "Enter") e.target.blur();           // blur applies the new format
    return;
  }
  if (!selected) return;
  const { x1, y1, x2, y2 } = selected;
  const lastRow = sheet.getData().length - 1;

  // Tab on the last column makes a new one and moves into it
  if (e.key === "Tab" && !e.shiftKey && x2 >= columns.length - 1) {
    stop(e);
    if (sheet.edition) sheet.closeEditor(sheet.edition[0], true);
    return later(async () => {
      await createColumn();
      await load();
      sheet.updateSelectionFromCoords(columns.length - 1, y1, columns.length - 1, y1);
    });
  }
  if (sheet.edition) return;                        // leave typing alone

  // Ctrl+Arrow goes to the last filled cell; with Shift it selects up to it
  // Reset selection anchor when pressing plain Arrow keys (no Shift)
    if (!e.ctrlKey && !e.metaKey && !e.shiftKey && e.key.startsWith("Arrow")) {
      selAnchor = null;
    }

    // Ctrl+Arrow jumps Excel-style; Ctrl+Shift+Arrow extends the selection
    if ((e.ctrlKey || e.metaKey) && e.key.startsWith("Arrow")) {
      stop(e);
      return jump(e.key.slice(5), e.shiftKey);
    }
  if (e.code === "Space" && e.ctrlKey) sheet.updateSelectionFromCoords(x1, 0, x2, lastRow);
  else if (e.code === "Space" && e.shiftKey) sheet.updateSelectionFromCoords(0, y1, columns.length, y2);
  else if (e.key === "F2" && y1 === 0 && y2 === lastRow) rename(x1);
  else if (e.key === "Delete" || e.key === "Backspace") pressDelete();
  else return;
  stop(e);
}, true);

document.getElementById("addRow").onclick = () => change("/rows", "POST", { data: {} });

document.getElementById("deleteRow").onclick = deleteRows;

document.getElementById("deleteColumn").onclick = deleteColumns;

// clicks on the top bar must not clear the selection in the grid
document.querySelector("nav").addEventListener("mousedown", e => e.stopPropagation());

const typeList = document.getElementById("type");

typeList.onfocus = () => highlight(selected.x1);

typeList.onchange = () => {
  const x = selected.x1, kind = typeList.value;
  later(async () => {
    try {
      await send("/columns/" + columns[x].id + "/type", "PUT", { type: kind, month_first: monthFirst() });
    } finally {
      await load();
      highlight(x);                       // keep the column selected
    }
  });
};

dateView.onchange = () => {
  format = dateView.value = fixFormat(dateView.value);
  try { localStorage.setItem("dateView", format); } catch {}
  later(load);
};

document.getElementById("export").onclick = exportCSV;

document.getElementById("align").onclick = e => {
  const align = e.target.dataset.align;
  if (!align || !selected) return;
  const { x1, y1, x2, y2 } = selected;
  later(async () => {
    for (const column of columns.slice(x1, x2 + 1))
      await send("/columns/" + column.id + "/align", "PUT", { align });
    await load();
    sheet.updateSelectionFromCoords(x1, y1, x2, y2);
  });
};

// stop wrong characters while they are being typed
const RULES = {
  number: [t => t.startsWith("=") || /^-?\d*\.?\d*$/.test(t), "Numbers only (or a formula starting with =)"],
  code: [t => !/\s/.test(t), "A code cannot contain spaces"],
  date: [t => /^[\da-z\/.\- ,]*$/i.test(t), "Dates can use numbers, month names and / - ."]
};

let hintTimer;

grid.addEventListener("beforeinput", e => {
  const column = sheet.edition && columns[sheet.edition[2]];
  const rule = column && RULES[column.type];
  const added = e.data ?? e.dataTransfer?.getData("text");
  if (!rule || !added) return;
  const box = e.target, old = box.value ?? box.textContent;
  const next = box.selectionStart == null ? old + added
    : old.slice(0, box.selectionStart) + added + old.slice(box.selectionEnd);
  if (rule[0](next)) return;
  e.preventDefault();
  const hint = document.getElementById("hint");
  hint.textContent = rule[1];
  clearTimeout(hintTimer);
  hintTimer = setTimeout(() => hint.textContent = "", 2000);
}, true);

const size = document.getElementById("size");

const applySize = () => grid.style.setProperty("--size", size.value + "px");

try { size.value = localStorage.getItem("size") || "14"; } catch {}

size.onchange = () => { applySize(); try { localStorage.setItem("size", size.value); } catch {} };

applySize();

setInterval(refresh, 4 * 60 * 1000);

document.getElementById("logout").onclick = async () => {
  await queue;
  await send("/logout", "POST");
  location.href = "/login";
};

load();

// leave the page as soon as the login is no longer valid (e.g. server restarted)
async function checkLogin() {
  try {
    const { user } = await send("/session");      // a 401 goes to the login page
    document.getElementById("logout").textContent = "Log out (" + user + ")";
  } catch {}                                      // server is off: try again later
}
checkLogin();
setInterval(checkLogin, 15 * 1000);
window.addEventListener("focus", checkLogin);
window.addEventListener("pageshow", e => { if (e.persisted) location.reload(); });   // Back button
