const box = document.getElementById("box");

// our own warning box; resolves to true only if OK is pressed
function ask(message, okText = "OK", canCancel = true) {
  document.getElementById("message").textContent = message;
  document.getElementById("yes").textContent = okText;
  document.getElementById("no").hidden = !canCancel;
  box.returnValue = "no";
  box.showModal();
  return new Promise(done => box.onclose = () => done(box.returnValue === "yes"));
}

const tell = message => ask(message, "OK", false);

async function send(url, method = "GET", body) {
  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body && JSON.stringify(body)
  });
  if (res.status === 401) location.href = "/login";
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Server error " + res.status);
  return data;
}

// every change goes through here; errors pop up
const later = task => queue = queue.then(task).catch(e => tell("Not saved: " + (e.message === "Not Found" ? "the server is out of date. Update main.py and restart it." : e.message)));

const change = (url, method, body) => later(async () => { await send(url, method, body); await load(); });
