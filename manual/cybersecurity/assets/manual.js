(() => {
  const root = document.body.dataset.root || ".";
  const navigationScript=document.createElement("script");
  navigationScript.src=`${root}/assets/navigation-data.js`;
  navigationScript.onload=()=>initialize(root,window.DCSSF_NAVIGATION||[]);
  navigationScript.onerror=()=>{const sidebar=document.querySelector("#sidebar");if(sidebar)sidebar.textContent="Indice non disponibile"};
  document.head.append(navigationScript);
  function initialize(root,pages){
    if(!Array.isArray(pages)||!pages.length){const sidebar=document.querySelector("#sidebar");if(sidebar)sidebar.textContent="Indice non disponibile";return}
  const sidebar=document.querySelector("#sidebar");
  const manualBase=new URL(root,location.href);
  const routePath=path=>{const pathname=new URL(path,location.href).pathname;return pathname.endsWith("/")?`${pathname}index.html`:pathname};
  const scrollKey=`dcssf-sidebar-scroll:${manualBase.pathname}:${routePath(location.href)}`;
  if(sidebar){
    const switcher=document.createElement("a");
    switcher.className="manual-switch";
    switcher.href=new URL("../reference/index.html",manualBase).href;
    switcher.textContent="Riferimento tecnico →";
    sidebar.append(switcher);
    const links=[];
    const seenSidebar=new Set();
    const currentPath=routePath(location.href);
    for(const [section,items] of pages){
      const uniqueItems=items.filter(([href])=>{if(seenSidebar.has(href))return false;seenSidebar.add(href);return true});
      if(!uniqueItems.length)continue;
      const h=document.createElement("h2");h.textContent=section;sidebar.append(h);
      for(const [href,label] of uniqueItems){
        const a=document.createElement("a");a.href=`${root}/${href}`;a.textContent=label;
        const active=routePath(`${root}/${href}`)===currentPath;
        a.classList.toggle("active",active);if(active)a.setAttribute("aria-current","page");links.push(a);sidebar.append(a)
      }
    }
    const saveSidebarPosition=()=>{try{sessionStorage.setItem(scrollKey,String(sidebar.scrollTop))}catch{}};
    const restoreSidebarPosition=()=>{try{const saved=sessionStorage.getItem(scrollKey);if(saved!==null)sidebar.scrollTop=Number(saved)}catch{}};
    const revealActiveLink=()=>{const active=sidebar.querySelector('a.active');if(!active)return;const box=sidebar.getBoundingClientRect(),link=active.getBoundingClientRect();if(link.top<box.top)sidebar.scrollTop-=box.top-link.top;else if(link.bottom>box.bottom)sidebar.scrollTop+=link.bottom-box.bottom;saveSidebarPosition()};
    sidebar.addEventListener("click",event=>{const link=event.target.closest("a");if(link&&sidebar.contains(link)){saveSidebarPosition();if(link.pathname===location.pathname&&link.hash){links.forEach(item=>{const current=item.href===link.href;item.classList.toggle("active",current);if(current)item.setAttribute("aria-current","page");else item.removeAttribute("aria-current")})}}});
    window.addEventListener("pagehide",saveSidebarPosition);
    const restoreSidebar=()=>requestAnimationFrame(()=>{restoreSidebarPosition();revealActiveLink()});
    window.addEventListener("pageshow",restoreSidebar);
    restoreSidebar();
  }
  const mainContent=document.querySelector("main.content");
  if(mainContent&&!mainContent.querySelector(".manual-footer")){
    const footer=document.createElement("footer");footer.className="manual-footer";
    const label=document.createElement("span");label.textContent="Franco Arcieri · Manuale professionale di cybersecurity";
    const link=document.createElement("a");link.href=`${root}/autore.html`;link.textContent="Informazioni editoriali";
    footer.append(label,link);mainContent.append(footer);
  }
  document.querySelectorAll("pre").forEach(pre=>{
    const code=pre.querySelector("code"); if(!code)return;
    const b=document.createElement("button");b.className="copy";b.type="button";b.textContent="Copia";b.addEventListener("click",async()=>{const value=code.textContent;try{if(navigator.clipboard&&typeof navigator.clipboard.writeText==="function"){await navigator.clipboard.writeText(value);b.textContent="Copiato";setTimeout(()=>b.textContent="Copia",1200);return}}catch{}const range=document.createRange();range.selectNodeContents(code);const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);b.textContent="Testo selezionato · Ctrl+C"});pre.append(b);
    const re=/(\/\*[\s\S]*?\*\/|\(\*[\s\S]*?\*\)|\/\/[^\n]*|;[^\n]*|"(?:\\.|[^"\\])*"|\b(?:DEFINE|OBSERVABLE|DICTIONARY|IPS|IDS|CONDITION|ACTION|WHEN|WITH|VAR|NEXT|AND|OR|OR_ELSE|REPORT|CAT|FORMAT|CALL|SET|IS|IN|EXISTS|TRUE|FALSE|NULL|UNDEFINED|TIMEOUT|ANSWER|TRACE|TCP_REDIRECT|HTTP_REDIRECT|IPSET|URLSET|TIMESET|PATTERN|ADD|DEL|ENABLE|DISABLE|SCM_MANAGE|SCM_GIVE)\b|\b\d+(?:\.\d+)?\b|[+*/<>=!-])/g;
    const raw=code.textContent;let out="",last=0,m;while((m=re.exec(raw))){out+=escape(raw.slice(last,m.index));const s=m[0],cls=s.startsWith("//")||s.startsWith(";")||s.startsWith("/*")||s.startsWith("(*")?"comment":s.startsWith('"')?"str":/^\d/.test(s)?"num":/^[+*/<>=!-]$/.test(s)?"operator":"kw";out+=`<span class="${cls}">${escape(s)}</span>`;last=m.index+s.length}out+=escape(raw.slice(last));code.innerHTML=out;
  });
  function escape(s){return s.replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
  const themeButton=document.querySelector("#theme");let saved="";try{saved=localStorage.getItem("dcssf-doc-theme")||""}catch{}if(saved)document.documentElement.dataset.theme=saved;themeButton?.addEventListener("click",()=>{const t=document.documentElement.dataset.theme==="dark"?"light":"dark";document.documentElement.dataset.theme=t;try{localStorage.setItem("dcssf-doc-theme",t)}catch{}});
  const menuButton=document.querySelector("#menu");
  const closeMenu=returnFocus=>{sidebar?.classList.remove("open");menuButton?.setAttribute("aria-expanded","false");menuButton?.setAttribute("aria-label","Apri menu");if(returnFocus)menuButton?.focus()};
  menuButton?.setAttribute("aria-expanded","false");
  menuButton?.setAttribute("aria-label","Apri menu");
  menuButton?.addEventListener("click",()=>{const open=sidebar?.classList.toggle("open")||false;menuButton.setAttribute("aria-expanded",String(open));menuButton.setAttribute("aria-label",open?"Chiudi menu":"Apri menu")});
  document.addEventListener("keydown",event=>{if(event.key==="Escape"&&sidebar?.classList.contains("open"))closeMenu(true)});
  sidebar?.addEventListener("click",event=>{if(event.target.closest("a"))closeMenu(false)});
  const q=document.querySelector("#site-search"),results=document.querySelector("#search-results");let index=[];
  const s=document.createElement("script");s.src=`${root}/assets/search-index.js`;s.onload=()=>{index=window.DCSSF_SEARCH_INDEX||[]};document.head.append(s);
  q?.addEventListener("input",()=>{results.replaceChildren();const term=q.value.trim().toLowerCase();if(term.length<2)return;const hits=index.map(x=>({...x,score:(x.title+" "+x.text).toLowerCase().split(term).length-1})).filter(x=>x.score>0).sort((a,b)=>b.score-a.score).slice(0,12);for(const hit of hits){const a=document.createElement("a");a.href=`${root}/${hit.href}`;a.innerHTML=`${escape(hit.title)}<small>${escape(hit.text.slice(0,170))}…</small>`;results.append(a)}if(!hits.length){const p=document.createElement("p");p.textContent="Nessun risultato";p.style.padding=".5rem 1rem";results.append(p)}});
  document.addEventListener("click",e=>{if(!e.target.closest(".top-actions"))results?.replaceChildren()});
  const navItems=[];for(const [,items] of pages)for(const item of items)navItems.push(item);
  const currentPath=routePath(location.href);const pos=navItems.findIndex(([href])=>routePath(`${root}/${href}`)===currentPath);const nav=document.querySelector("#chapter-nav");if(nav&&pos>=0){for(const [idx,label] of [[pos-1,"← Precedente"],[pos+1,"Successivo →"]]){if(idx<0||idx>=navItems.length)continue;const a=document.createElement("a");a.href=`${root}/${navItems[idx][0]}`;a.textContent=`${label}: ${navItems[idx][1]}`;nav.append(a)}}
  }
})();
