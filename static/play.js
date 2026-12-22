"use strict";

const $ = id => document.getElementById(id);
const socket = io();
const dialog = $("dialog");
const storageKey = "cup-seat";
const puzzles = [...document.querySelectorAll("[data-slug]")];
const solved = new Set(JSON.parse(localStorage.getItem("cup-solved") || "[]"));
let state = null, entryMode, toastTimer, timer, resuming = false;
let sound = localStorage.getItem("cup-audio") === "yes", audio;

function text(id, value) { $(id).textContent = value; }
function show(id, visible) { $(id).hidden = !visible; }
function click(id, handler) { $(id).addEventListener("click", handler); }
function element(tag, value, css) {
  const node = document.createElement(tag);
  node.textContent = value;
  if (css) node.className = css;
  return node;
}
function display(value) {
  if (typeof value === "boolean") return value ? "True" : "False";
  return Array.isArray(value) ? `[${value.join(", ")}]` : String(value);
}
function notify(message) {
  if (dialog.open) {
    text("error", message);
    show("error", true);
    return;
  }
  text("toast", message);
  show("toast", true);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => show("toast", false), 3200);
}
function openDialog(id) {
  show("error", false);
  for (const section of dialog.querySelectorAll(":scope > section, :scope > form")) {
    section.hidden = section.id !== id;
  }
  dialog.showModal();
}
function send(action, fields = {}) {
  if (!socket.connected || resuming) return notify("Waiting for the server. Please retry shortly.");
  socket.emit("play", {action, match: state?.match, ...fields});
}
function beep(frequency = 480) {
  if (!sound || !window.AudioContext) return;
  audio ||= new AudioContext();
  const oscillator = audio.createOscillator();
  const volume = audio.createGain();
  oscillator.type = "square";
  oscillator.frequency.value = frequency;
  volume.gain.setValueAtTime(0.04, audio.currentTime);
  volume.gain.exponentialRampToValueAtTime(0.001, audio.currentTime + 0.12);
  oscillator.connect(volume).connect(audio.destination);
  oscillator.start();
  oscillator.stop(audio.currentTime + 0.13);
}
function soundButton() {
  const button = $("sound");
  button.querySelector("use").setAttribute("href", sound ? "#i-sound" : "#i-muted");
  button.title = sound ? "Mute sound" : "Enable sound";
  button.setAttribute("aria-label", button.title);
}
soundButton();
click("sound", () => {
  sound = !sound;
  localStorage.setItem("cup-audio", sound ? "yes" : "no");
  soundButton();
  beep();
});
click("how", () => openDialog("guide"));
click("close", () => dialog.close());
click("stay", () => dialog.close());
dialog.addEventListener("click", e => {
  if (e.target === dialog && !dialog.matches(":hover")) dialog.close();
});
click("board", async () => {
  openDialog("ranks");
  text("standings", "Loading…");
  try {
    const response = await fetch("/leaders", {cache: "no-store"});
    if (!response.ok) throw Error();
    const rows = await response.json();
    text("standings", rows.length ? "" : "No winners yet. Play a duel to earn the first spot.");
    rows.forEach((row, index) => {
      const line = element("div", "", "standing");
      line.append(element("b", `${index + 1}. ${row.name}`),
                  element("span", `${row.wins} ${row.wins === 1 ? "win" : "wins"}`),
                  element("small", `${(row.fastest / 1000).toFixed(2)}s`));
      $("standings").append(line);
    });
  } catch {
    text("standings", "Leaderboard unavailable. Please try again.");
  }
});
click("practice", () => {
  text("solved", `${solved.size} of ${puzzles.length} solved on this browser`);
  puzzles.forEach((item, i) => {
    item.querySelector("small").textContent = solved.has(item.dataset.slug)
      ? "✓" : String(i + 1).padStart(2, "0");
  });
  openDialog("picker");
});
puzzles.forEach(item => item.onclick = () => send("practice", {slug: item.dataset.slug}));
for (const mode of ["create", "join"]) {
  click(mode, () => {
    entryMode = mode;
    const join = mode === "join";
    text("entryTitle", join ? "Join a duel" : "Create a duel");
    text("enter", join ? "Join room" : "Create room");
    show("codeLabel", join);
    $("room").disabled = !join;
    $("room").required = join;
    $("name").value = sessionStorage.getItem("cup-name") || "";
    openDialog("entry");
    $("name").focus();
  });
}
$("entry").onsubmit = e => {
  e.preventDefault();
  const name = $("name").value.trim();
  sessionStorage.setItem("cup-name", name);
  send(entryMode, {name, code: $("room").value.trim()});
};
click("copy", async () => {
  try {
    await navigator.clipboard.writeText(state.code);
    notify("Room code copied");
  } catch { notify(`Share this code: ${state.code}`); }
});
click("ready", () => send("ready"));
click("reveal", () => send("reveal"));
click("again", () => {
  if (state.mode === "duel") return send("ready");
  const i = puzzles.findIndex(item => item.dataset.slug === state.puzzle.slug);
  send("next", {slug: puzzles[(i + 1) % puzzles.length].dataset.slug});
});
function leave() {
  if (!state) return;
  if (state.phase !== "playing") return send("leave");
  text("warning", state.mode === "solo" ? "Your current attempts will be cleared." :
    "You won’t be able to rejoin. Your best accepted input will still count at the deadline.");
  openDialog("confirm");
}
for (const id of ["leave", "exit", "brand"]) click(id, leave);
click("quit", () => { dialog.close(); send("leave"); });

function parseInput() {
  const raw = $("values").value.trim();
  if (!raw || raw === "[]") return [];
  if (!/^(?:\[\s*)?(?:-1|[012])(?:\s*,\s*(?:-1|[012]))*(?:\s*\])?$/.test(raw)
      || raw.startsWith("[") !== raw.endsWith("]")) {
    throw Error("Try comma-separated values, such as [0, 1, 2].");
  }
  return raw.replace(/[\[\]]/g, "").split(",").map(Number);
}
click("clear", () => { $("values").value = ""; $("values").focus(); });
$("pad").onclick = e => {
  if (e.target.dataset.n === undefined) return;
  try {
    const values = parseInput();
    if (values.length >= 6) return notify("Six numbers is the limit.");
    values.push(Number(e.target.dataset.n));
    $("values").value = display(values);
  } catch (err) { notify(err.message); }
};
$("guess").onsubmit = e => {
  e.preventDefault();
  try { send("submit", {values: parseInput()}); }
  catch (err) { notify(err.message); }
};

function highlight(code, target = "code") {
  const keywords = /(\b(?:def|if|in|for|return|while|else|and|or|not|True|False)\b)|(\b(?:max|min|range|len|enumerate|set|solve)\b)|(\b\d+\b)/g;
  $(target).replaceChildren(...code.split("\n").map(line => {
    const row = element("span", "");
    let offset = 0;
    for (const m of line.matchAll(keywords)) {
      row.append(line.slice(offset, m.index), element(m[1] ? "b" : m[2] ? "i" : "em", m[0]));
      offset = m.index + m[0].length;
    }
    row.append(line.slice(offset));
    return row;
  }));
}
function outputs(container, result, reveal = false) {
  container.replaceChildren();
  if (!result) return;
  const title = reveal ? "" : result.valid ? "Bug found! " : "Outputs match. Try again. ";
  const verdict = element("div", title + display(result.values),
                          `verdict ${result.valid ? "valid" : "invalid"}`);
  const values = element("div", "", "outputs");
  for (const [label, value] of [["Expected", result.expected], ["Buggy output", result.actual]]) {
    const box = element("div", label);
    box.append(element("strong", display(value)));
    values.append(box);
  }
  container.append(verdict, values);
}
function players(phase) {
  const items = state.players.map(p => {
    const line = element("div", p.name + (p.me ? " (you)" : ""),
                         p.leading ? "seat leading" : "seat");
    let status = p.ready ? "Ready" : "Waiting";
    if (phase !== "waiting") {
      status = p.length ? `Best length ${p.length}` : "No catch yet";
      if (phase === "finished") status = p.best ? display(p.best.values) : "No catch";
      if (p.leading) status = (phase === "finished" ? "Won · " : "Leads · ") + status;
      if (p.ready) status += " · Ready";
    }
    if (!p.online) status = "Offline · " + status;
    line.append(element("small", status));
    return line;
  });
  if (items.length === 1) items.push(element("div", "Waiting for player two…", "seat"));
  $(phase === "waiting" ? "seats" : "scores").replaceChildren(...items);
}
function startTimer(data) {
  clearInterval(timer);
  $("timer").classList.remove("urgent");
  if (data.mode === "solo") return text("timer", "Untimed");
  if (data.phase !== "playing") return text("timer", data.code);
  const until = performance.now() + (data.puzzle ? data.remaining : data.countdown);
  const tick = () => {
    const seconds = Math.max(0, Math.ceil((until - performance.now()) / 1000));
    if (!data.puzzle) {
      text("digit", seconds || "Go!");
      text("timer", "Ready");
    } else {
      text("timer", seconds === 60 ? "01:00" : `00:${String(seconds).padStart(2, "0")}`);
      $("timer").classList.toggle("urgent", seconds <= 10);
    }
    if (!seconds) clearInterval(timer);
  };
  tick();
  timer = setInterval(tick, 100);
}
function render(data) {
  const previous = state;
  state = data;
  const duel = data.mode === "duel";
  const done = data.phase === "finished";
  const me = data.players.find(p => p.me);
  const fresh = previous?.match !== data.match;
  if (fresh) {
    $("values").value = "";
    dialog.close();
    window.scrollTo(0, 0);
  }
  show("home", false);
  show("game", true);
  show("waiting", data.phase === "waiting");
  show("count", data.phase === "playing" && !data.puzzle);
  show("arena", !!data.puzzle);
  text("modeName", duel ? "1v1 duel" : "Solo practice");
  startTimer(data);
  show("scores", duel);
  if (duel) players(data.phase);
  if (data.phase === "waiting") {
    text("roomCode", data.code);
    text("ready", me.ready ? "Ready · Waiting for opponent" : "I'm ready");
    $("ready").disabled = me.ready;
  }
  if (!data.puzzle) return;
  const puzzle = data.puzzle;
  if (fresh || !previous?.puzzle) {
    text("title", puzzle.title);
    text("prompt", puzzle.prompt);
    text("topic", puzzle.topic);
    text("difficulty", puzzle.difficulty);
    $("difficulty").className = "tag " + puzzle.difficulty;
    highlight(puzzle.code);
    beep();
  }
  if (!duel && me.best) {
    solved.add(puzzle.slug);
    localStorage.setItem("cup-solved", JSON.stringify([...solved]));
  }
  show("compose", !done);
  show("result", done);
  show("reveal", !duel);
  if (!done) {
    text("attempts", `Attempts: ${me.attempts}`);
    text("best", `Best length: ${me.length || "—"}`);
    outputs($("feedback"), data.last);
    if (data.last && previous?.players.find(p => p.me).attempts !== me.attempts) {
      beep(data.last.valid ? 790 : 220);
    }
    return;
  }
  if (previous?.phase !== "finished") {
    dialog.close();
    beep(660);
  }
  const winner = data.players.find(p => p.leading);
  const optimal = me.length === data.answer.values.length;
  text("outcome", duel
    ? (winner ? (winner.me ? "You win!" : `${winner.name} wins!`) : "No winner this time")
    : (optimal ? "Shortest input found!" : me.best ? "You found the bug!" : "Here's the trick"));
  const tied = winner && data.players.every(p => p.length === winner.length);
  let summary = me.best ? `Your best: ${display(me.best.values)}.` : "No counterexample submitted by you.";
  if (duel && tied) summary += " The first accepted input of that length won.";
  if (data.saved === false) summary += " Leaderboard update failed.";
  text("summary", summary);
  outputs($("solution"), data.answer, true);
  text("reason", data.explanation);
  text("again", !duel ? "Next puzzle" : me.ready ? "Waiting for opponent…" : "Play again");
  $("again").disabled = duel && me.ready;
}
function lobby() {
  sessionStorage.removeItem(storageKey);
  clearInterval(timer);
  state = null;
  dialog.close();
  show("game", false);
  show("home", true);
  window.scrollTo(0, 0);
}
function connection(online) {
  const badge = document.querySelector(".status");
  badge.textContent = online ? "Online" : "Reconnecting";
  badge.classList.toggle("on", online);
}
socket.on("connect", () => {
  connection(true);
  const seat = JSON.parse(sessionStorage.getItem(storageKey) || "null");
  if (seat) {
    resuming = true;
    socket.emit("play", {action: "resume", ...seat});
  }
});
socket.on("disconnect", () => { connection(false); notify("Connection lost. Reconnecting…"); });
socket.on("connect_error", () => connection(false));
socket.on("seat", seat => {
  resuming = false;
  sessionStorage.setItem(storageKey, JSON.stringify(seat));
  show("toast", false);
});
socket.on("notice", message => {
  if (resuming) { resuming = false; lobby(); }
  notify(message);
});
socket.on("left", lobby);
socket.on("state", render);

// Replays are read-only. The server owns the selected attempt and function.
let frames = [];
function step(index) {
  const frame = frames[index];
  if (!frame) return;
  $("scrub").value = index;
  $("prevStep").disabled = index === 0;
  $("nextStep").disabled = index === frames.length - 1;
  text("stepCount", `Step ${index + 1} of ${frames.length} · Line ${frame.line}`);
  const lines = $("traceCode").children;
  for (let i = 0; i < lines.length; i++) lines[i].classList.toggle("active", i === frame.line - 1);
  const locals = Object.entries(frame.variables).map(([name, value]) => name + " = " + value);
  text("locals", locals.join("   ·   ") || "Function entry");
}
function loadAttempt() {
  const index = Number($("attempt").value);
  const attempt = index < 0 ? state.answer : state.history[index];
  outputs($("compare"), attempt, true);
  highlight(state.puzzle.code, "traceCode");
  frames = [];
  text("locals", "Loading steps…");
  text("stepCount", "");
  send("replay", {index});
}
click("replay", () => {
  $("attempt").replaceChildren(new Option("Shortest example · " + display(state.answer.values), "-1"));
  state.history.forEach((item, i) => {
    const time = (item.elapsed / 1000).toFixed(2);
    $("attempt").add(new Option(`${time}s · ${item.name} · ${display(item.values)}`, String(i)));
  });
  openDialog("playback");
  loadAttempt();
});
$("attempt").onchange = loadAttempt;
$("scrub").oninput = e => step(Number(e.target.value));
click("prevStep", () => step(Number($("scrub").value) - 1));
click("nextStep", () => step(Number($("scrub").value) + 1));
socket.on("trace", data => {
  if (data.match !== state?.match || data.index !== Number($("attempt").value)) return;
  frames = data.steps;
  $("scrub").max = frames.length - 1;
  step(0);
});
