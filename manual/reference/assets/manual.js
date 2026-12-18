(() => {
  const root = document.body.dataset.root || ".";
  const manualBase = new URL(root.endsWith("/") ? root : `${root}/`, location.href);
  const menuButton = document.querySelector("#menu");
  const sidebar = document.querySelector("#sidebar");

  function localUrl(path) {
    if (!path || path.startsWith("/") || path.includes("\\")) return null;
    const target = new URL(path, manualBase);
    return target.origin === manualBase.origin && target.pathname.startsWith(manualBase.pathname)
      ? target
      : null;
  }

  function loadAsset(name, ready) {
    const url = localUrl(`assets/${name}`);
    if (!url) return;
    const script = document.createElement("script");
    script.src = url.href;
    script.onload = ready;
    document.head.append(script);
  }

  function makeLink(href, label, activePath) {
    const target = localUrl(href);
    if (!target) return null;
    const a = document.createElement("a");
    a.href = target.href;
    a.textContent = label;
    if (target.pathname === activePath) {
      a.classList.add("active");
      a.setAttribute("aria-current", "page");
    }
    a.addEventListener("click", () => closeMenu(false));
    return a;
  }

  function closeMenu(returnFocus) {
    sidebar?.classList.remove("open");
    menuButton?.setAttribute("aria-expanded", "false");
    menuButton?.setAttribute("aria-label", "Apri menu");
    if (returnFocus) menuButton?.focus();
  }

  menuButton?.setAttribute("aria-expanded", "false");
  menuButton?.setAttribute("aria-label", "Apri menu");
  menuButton?.addEventListener("click", () => {
    const open = sidebar?.classList.toggle("open") || false;
    menuButton.setAttribute("aria-expanded", String(open));
    menuButton.setAttribute("aria-label", open ? "Chiudi menu" : "Apri menu");
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && sidebar?.classList.contains("open")) closeMenu(true);
  });

  loadAsset("navigation-data.js", () => {
    if (!sidebar || !Array.isArray(window.DCSSF_NAVIGATION)) return;
    const activePath = location.pathname.endsWith("/") ? `${location.pathname}index.html` : location.pathname;
    const switcher = document.createElement("a");
    switcher.className = "manual-switch";
    switcher.href = new URL("../cybersecurity/index.html", manualBase).href;
    switcher.textContent = "Manuale professionale di cybersecurity →";
    sidebar.append(switcher);
    for (const [section, items] of window.DCSSF_NAVIGATION) {
      if (!Array.isArray(items)) continue;
      const links = items.map(([href, label]) => makeLink(href, label, activePath)).filter(Boolean);
      if (!links.length) continue;
      const heading = document.createElement("h2");
      heading.textContent = section;
      sidebar.append(heading, ...links);
    }
  });

  loadAsset("search-index.js", () => {
    const index = window.DCSSF_SEARCH_INDEX || [];
    const input = document.querySelector("#site-search");
    const results = document.querySelector("#search-results");
    input?.addEventListener("input", () => {
      results?.replaceChildren();
      const term = input.value.trim().toLowerCase();
      if (term.length < 2 || !results) return;
      for (const item of index.filter(x => (x.title + " " + x.text).toLowerCase().includes(term)).slice(0, 12)) {
        const a = makeLink(item.href, item.title, "");
        if (a) results.append(a);
      }
    });
  });

  document.querySelectorAll("pre").forEach(pre => {
    const code = pre.querySelector("code");
    if (!code) return;
    const button = document.createElement("button");
    button.className = "copy";
    button.type = "button";
    button.textContent = "Copia";
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(code.innerText);
        button.textContent = "Copiato";
      } catch {
        button.textContent = "Seleziona il codice";
      }
    });
    pre.append(button);
  });

  const theme = document.querySelector("#theme");
  try {
    const saved = localStorage.getItem("dcssf-doc-theme");
    if (saved) document.documentElement.dataset.theme = saved;
  } catch {}
  theme?.addEventListener("click", () => {
    const value = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = value;
    try { localStorage.setItem("dcssf-doc-theme", value); } catch {}
  });
})();
