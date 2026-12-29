const menu = document.querySelector("#menu");
const navigation = document.querySelector("#navigation");
const language = document.querySelector("#language");
const languages = [...language.querySelectorAll("a")];
const preference = "m2t.language";

function preferredLanguage() {
  try {
    const saved = localStorage.getItem(preference);
    const choice = languages.find(link => link.lang === saved);
    if (choice) return choice;
  } catch {
    // Storage can be disabled independently of browser language settings.
  }
  const primary = tag => tag.toLowerCase().split("-")[0];
  const tags = navigator.languages?.length ? navigator.languages : [navigator.language];
  for (const tag of tags) {
    const match = languages.find(link => primary(link.lang) === primary(tag));
    if (match) return match;
  }
}

function localeURL(link, override = "") {
  const destination = new URL(location.origin);
  destination.pathname = link.pathname;
  destination.search = override;
  destination.hash = location.hash;
  return destination.href;
}

let redirecting = false;
if (location.pathname === "/") {
  if (new URLSearchParams(location.search).get("lang") === "en") {
    // One navigation only, even if an older preference is still readable.
    history.replaceState(null, "", "/" + location.hash);
  } else {
    const choice = preferredLanguage();
    if (choice && choice.pathname !== "/") {
      redirecting = true;
      location.replace(localeURL(choice));
    }
  }
}

for (const link of languages) {
  link.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    let saved = false;
    try {
      localStorage.setItem(preference, link.lang);
      saved = localStorage.getItem(preference) === link.lang;
    } catch {
      // Direct locale paths still work. English needs to bypass detection once.
    }
    const override = !saved && link.lang === "en" ? "?lang=en" : "";
    location.assign(localeURL(link, override));
  });
}

menu.hidden = false;
menu.addEventListener("click", () => {
  menu.ariaExpanded = String(menu.ariaExpanded !== "true");
  language.open = false;
});
document.addEventListener("keydown", event => {
  if (event.key !== "Escape") return;
  if (language.open) {
    language.open = false;
    language.querySelector("summary").focus();
  } else if (menu.ariaExpanded === "true") {
    menu.ariaExpanded = "false";
    menu.focus();
  }
});
document.addEventListener("focusin", event => {
  if (!language.contains(event.target)) language.open = false;
  if (event.target !== menu && !navigation.contains(event.target)) menu.ariaExpanded = "false";
});
document.addEventListener("click", event => {
  if (menu.contains(event.target)) return;
  menu.ariaExpanded = "false";
  if (language.contains(event.target) && !event.target.closest("a")) return;
  language.open = false;
});

function numberedButton(label, index, numberClass) {
  const button = document.createElement("button");
  const number = document.createElement("span");
  number.className = numberClass;
  number.ariaHidden = "true";
  number.textContent = String(index + 1).padStart(2, "0");
  button.append(number, label);
  return button;
}

const steps = [...document.querySelectorAll("[data-step]")];
const tablist = document.querySelector("#steps");
const flow = document.querySelector("#flow");
const previous = document.querySelector("#previous");
const next = document.querySelector("#next");
let current = 0;

const tabs = steps.map((step, index) => {
  const tab = numberedButton(step.dataset.label, index, "marker");
  tab.id = step.dataset.step;
  tab.role = "tab";
  tab.setAttribute("aria-controls", "flow");
  tab.addEventListener("click", () => selectStep(index));
  tablist.append(tab);
  return tab;
});

function selectStep(index) {
  if (!steps[index]) return;
  current = index;
  tabs.forEach((tab, i) => {
    tab.ariaSelected = String(i === index);
    tab.tabIndex = i === index ? 0 : -1;
    tab.classList.toggle("past", i < index);
    steps[i].hidden = i !== index;
  });
  tablist.style.setProperty("--progress", `${100 * index / (steps.length - 1)}%`);
  flow.setAttribute("aria-labelledby", tabs[index].id);
  previous.ariaDisabled = String(index === 0);
  next.ariaDisabled = String(index === steps.length - 1);
}

tablist.addEventListener("keydown", event => {
  const count = steps.length;
  const right = document.documentElement.dir === "rtl" ? -1 : 1;
  const target = {
    ArrowRight: (current + count + right) % count,
    ArrowLeft: (current + count - right) % count,
    Home: 0,
    End: count - 1,
  }[event.key];
  if (target === undefined) return;
  event.preventDefault();
  selectStep(target);
  tabs[target].focus();
});
previous.addEventListener("click", () => selectStep(current - 1));
next.addEventListener("click", () => selectStep(current + 1));
flow.role = "tabpanel";
flow.tabIndex = 0;
tablist.hidden = false;
document.querySelector(".controls").hidden = false;
selectStep(0);

function enableCopy(panel) {
  const message = panel.querySelector(".message");
  const help = panel.querySelector(".prompt-help");
  const button = panel.querySelector("button");
  button.hidden = false;
  button.addEventListener("click", async () => {
    help.textContent = "";
    try {
      await navigator.clipboard.writeText(message.textContent);
      if (panel.dataset.installPrompt !== undefined) {
        panel.dispatchEvent(new Event("install-prompt-copied", { bubbles: true }));
      }
      help.textContent = panel.dataset.copied || document.body.dataset.copied;
    } catch {
      if (!message.isConnected) return;
      window.getSelection().selectAllChildren(message);
      help.textContent = panel.dataset.manual || document.body.dataset.manual;
    }
  });
}

const choices = document.querySelector("#choices");
const example = document.querySelector("#example");
const tasks = [...example.children];
function selectTask(task, selected) {
  for (const button of choices.children) button.ariaPressed = String(button === selected);
  const panel = task.cloneNode(true);
  enableCopy(panel);
  example.replaceChildren(panel);
}
tasks.forEach((task, index) => {
  const button = numberedButton(task.dataset.task, index, "num");
  button.className = "choice";
  button.addEventListener("click", () => selectTask(task, button));
  choices.append(button);
});
choices.hidden = false;
selectTask(tasks[0], choices.firstElementChild);
document.querySelectorAll("#prompt .panel").forEach(enableCopy);
