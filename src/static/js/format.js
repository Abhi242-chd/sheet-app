const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");

// a format needs a day, a month and a year, e.g. DD-MM-YYYY or MMM DD, YYYY
const DAYS = "Sunday Monday Tuesday Wednesday Thursday Friday Saturday".split(" ");

const FULL = "January February March April May June July August September October November December".split(" ");

// correct what was typed to the closest valid format
function fixFormat(text) {
  let f = text.toUpperCase()
    .replace(/[^DMY\W_]/g, "")                        // drop other letters
    .replace(/D+/g, d => d.length > 4 ? "DDDD" : d.length < 2 ? "DD" : d)
    .replace(/M+/g, m => m.length > 4 ? "MMMM" : m.length < 2 ? "MM" : m)
    .replace(/Y+/g, "YYYY").trim();
  if (!/(^|[^D])DD([^D]|$)/.test(f))                   // needs the day number
    f = /DDD/.test(f) ? f.replace(/D{3,4}/, "$& DD") : "DD " + f;
  if (!/MM/.test(f)) f += " MM";
  if (!/Y/.test(f)) f += " YYYY";
  return f;
}

// used only when a date like 03/04/2026 could mean two things
const monthFirst = () => format.indexOf("MM") < format.indexOf("DD");

// dates are stored as YYYY-MM-DD; this only changes how they look
function show(value, column) {
  const m = column.type === "date" && /^(\d{4})-(\d\d)-(\d\d)$/.exec(value);
  if (!m) return value ?? "";
  const day = DAYS[new Date(value + "T00:00:00Z").getUTCDay()];
  const parts = { YYYY: m[1], MMMM: FULL[m[2] - 1], MMM: MONTHS[m[2] - 1], MM: m[2], DDDD: day, DDD: day.slice(0, 3), DD: m[3] };
  return format.replace(/YYYY|MMMM|MMM|MM|DDDD|DDD|DD/g, token => parts[token]);
}
