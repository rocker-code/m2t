const menu = document.querySelector("#menu");
const navigation = document.querySelector("#navigation");

menu.addEventListener("click", () => {
  menu.ariaExpanded = String(menu.ariaExpanded !== "true");
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && menu.ariaExpanded === "true") {
    menu.ariaExpanded = "false";
    menu.focus();
  }
});
document.addEventListener("focusin", (event) => {
  if (event.target !== menu && !navigation.contains(event.target)) menu.ariaExpanded = "false";
});
document.addEventListener("click", (event) => {
  if (!menu.contains(event.target)) menu.ariaExpanded = "false";
});

const steps = [
  {
    name: "Prepare",
    title: "Check the project",
    detail: "The agent locates Magento and checks which test suites are configured. If a prerequisite is missing, it reports the blocker.",
  },
  {
    name: "Run",
    title: "Test the checkout change",
    detail: "The agent selects the integration tests for shipping addresses. M2T runs them against an isolated database and returns a summary.",
  },
  {
    name: "Iterate",
    title: "Verify the fix",
    detail: "The agent investigates why a whitespace-only postcode passed validation, adjusts the code and reruns the affected test.",
  },
  {
    name: "Dispose",
    title: "Return the patch for review",
    detail: "The agent removes its integration instance and reports the results. M2T keeps compatible dependencies available for future runs.",
  },
];

const tablist = document.querySelector("#steps");
const previous = document.querySelector("#previous");
const next = document.querySelector("#next");
let current = 0;

function numberedButton(label, index, numberClass) {
  const button = document.createElement("button");
  const number = document.createElement("span");
  number.className = numberClass;
  number.ariaHidden = "true";
  number.textContent = String(index + 1).padStart(2, "0");
  button.append(number, label);
  return button;
}

const tabs = steps.map(({ name }, index) => {
  const tab = numberedButton(name, index, "marker");
  tab.id = name.toLowerCase();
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
  });
  tablist.style.setProperty("--progress", `${100 * index / (steps.length - 1)}%`);
  document.querySelector("#flow").setAttribute("aria-labelledby", tabs[index].id);
  document.querySelector("#position").textContent = `Step 0${index + 1} / 04`;
  document.querySelector("#stage").textContent = steps[index].title;
  document.querySelector("#detail").textContent = steps[index].detail;
  previous.ariaDisabled = String(index === 0);
  next.ariaDisabled = String(index === steps.length - 1);
}

tablist.addEventListener("keydown", (event) => {
  const count = steps.length;
  const target = {
    ArrowRight: (current + 1) % count,
    ArrowLeft: (current + count - 1) % count,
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
selectStep(0);

const tasks = [
  {
    name: "Unit tests",
    prompt: "Use M2T to run the unit tests relevant to my changes in this worktree. Tell me which tests ran, how many passed or failed, and what you could not verify. Leave the code unchanged.",
    outcome: "Test selection, counts and failures",
  },
  {
    name: "Integration tests",
    prompt: "Use M2T to run the integration tests for the modules changed in this worktree. Use the isolated test database. Investigate failures and summarize their likely causes without editing the code.",
    outcome: "Affected modules and failure analysis",
  },
  {
    name: "GraphQL tests",
    prompt: "Use M2T to check the GraphQL setup and test the operations affected by my changes. Use only configured synthetic test data. If prerequisites are missing, explain what is needed.",
    outcome: "Operations tested and missing prerequisites",
  },
  {
    name: "E2E backend",
    prompt: "Use M2T to prepare the configured local Magento API for my end-to-end tests. Check that it responds and tell me how the test client can reach it. Keep it on loopback and report any missing configuration.",
    outcome: "Local API address and readiness",
  },
  {
    name: "PHP tooling",
    prompt: "Use M2T to check the PHP version inside the container and compare it with the project’s Composer requirements. Report any mismatch without changing the project.",
    outcome: "Runtime version and compatibility",
  },
  {
    name: "Git workflow",
    prompt: "Use m2t git status, m2t git diff and m2t git diff --cached to review changes in this worktree. Tell me which files belong in the next commit and suggest a commit message. Leave the working files and staging area unchanged.",
    outcome: "Change summary, files to commit and a suggested message",
  },
  {
    name: "Environment status",
    prompt: "Check the M2T environment in this worktree. Report which services are ready and what is blocking tests. Do not reset or remove anything.",
    outcome: "Service status and blockers",
  },
  {
    name: "Execution history",
    prompt: "Review the five most recent M2T runs in this worktree. Investigate the latest failure if there is one. Summarize the cause and the next step without sharing secrets or raw logs.",
    outcome: "Recent results and next steps",
  },
  {
    name: "Cleanup",
    prompt: "Use M2T to preview the GraphQL resources that would be removed for this worktree. Show me the scope and wait for my approval before deleting anything.",
    outcome: "Cleanup preview for approval",
  },
];

function showPrompt(container, { name, prompt, outcome }) {
  const panel = document.querySelector("#request").content.cloneNode(true);
  const message = panel.querySelector(".message");
  const help = panel.querySelector(".prompt-help");
  panel.querySelector(".bar span").textContent = `${name} prompt`;
  message.textContent = prompt;
  panel.querySelector(".outcome p").textContent = outcome;
  panel.querySelector("button").addEventListener("click", async () => {
    help.textContent = "";
    try {
      await navigator.clipboard.writeText(prompt);
      help.textContent = "Copied. Paste it into your agent’s chat and send it.";
    } catch {
      if (!message.isConnected) return;
      window.getSelection().selectAllChildren(message);
      help.textContent = "Copy the selected text manually, then paste it into your agent’s chat.";
    }
  });
  container.replaceChildren(panel);
}

const choices = document.querySelector("#choices");
function selectTask(task, selected) {
  for (const button of choices.children) button.ariaPressed = String(button === selected);
  showPrompt(document.querySelector("#example"), task);
}
tasks.forEach((task, index) => {
  const button = numberedButton(task.name, index, "num");
  button.className = "choice";
  button.addEventListener("click", () => selectTask(task, button));
  choices.append(button);
});
selectTask(tasks[0], choices.firstElementChild);
showPrompt(document.querySelector("#prompt"), {
  name: "Setup",
  prompt: "Follow https://github.com/rocker-code/m2t/blob/main/README.md to install M2T, configure this project and run one existing unit test.",
  outcome: "A setup summary and test result, or the exact step that needs your help.",
});
