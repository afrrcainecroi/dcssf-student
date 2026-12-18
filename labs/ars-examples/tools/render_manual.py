#!/usr/bin/env python3
"""Render the catalog-driven, offline Manual III ARS micro-example chapters."""
import html
import json
import re
from pathlib import Path
import shutil
import shlex
import urllib.parse

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = next(parent for parent in ROOT.parents if (parent / "manual").is_dir())
MANUAL = PROJECT_ROOT / "manual" / "cybersecurity"
DEST = MANUAL / "labs" / "first-page" / "ars-examples"
LEGACY_DEST = MANUAL / "tutorials" / "ars-examples"
LEGACY_LANDING = PROJECT_ROOT / "manual" / "reference" / "language" / "ars-examples.html"
EVIDENCE = PROJECT_ROOT / "docs" / "qualification" / "ARS-77-EVIDENCE.json"
ORDER = ["ips", "set-ip", "urlset", "dictionary", "ids", "operators", "cooperation"]
LABELS = {
    "ips": "A · Regole IPS", "set-ip": "B · SET e IPSET", "urlset": "C · URLSET e matching",
    "dictionary": "D · DICTIONARY", "ids": "E · Observation e IDS",
    "operators": "F · DCSSFR, NEXT e operatori", "cooperation": "G · Cooperazione IPS/IDS",
}
SEMANTICS = {
    "ips": "Nel riferimento del linguaggio le IPS sono valutate inline e in ordine; la prima regola che risponde o inoltra termina la decisione per quella richiesta. Per questo la protezione specifica precede il forwarding generico. La run indicata ha qualificato gli assert dei casi classificati PASS; le card SKIP restano probe senza oracolo.",
    "set-ip": "La fixture distingue host, wildcard e porta. Nel sorgente, un IPSET senza porta viene materializzato con porta wildcard, come :*; il producer HTTP costruisce net.ipsrc come IP sorgente più porta sorgente. Questa equivalenza di rappresentazione non prova che l’endpoint concreto osservato corrisponda: i casi IP sono probe SKIP.",
    "urlset": "Il producer IPS separa il path dalla query e mantiene il request-target in http.uri; in questo percorso http.url usa il path grezzo. Il producer IDS costruisce http.url dopo urldecode e poi compone http.uri con la query. Il parser IPS decodifica le chiavi e i valori query ma conserva 0_FULL_QUERY grezzo; i producer non hanno una normalizzazione indistinta. I probe URL-07/08 salvano REPORT reali, ma restano SKIP finché non viene approvato l’oracolo.",
    "dictionary": "Il dictionary condivide chiavi fra IPS e IDS. Una sequenza controllata può mostrare mutazioni visibili alla richiesta successiva; read-modify-write non va trattato come transazione atomica. Il caso concorrente è soltanto un probe.",
    "ids": "REPORT è asincrono rispetto alla risposta HTTP e non blocca la richiesta osservata. L’assenza di un report va controllata dopo una finestra definita, usando una directory fresca.",
    "operators": "La semantica documentata distingue AND su Observation successive, NEXT fra fasi, DCSSFR locale all’istanza, OR che valuta candidati e OR ELSE che sceglie in ordine. Un identificativo di transazione deve essere catturato e confrontato esplicitamente; non assumere isolamento automatico per tx. TIMEOUT genera una distinta Observation VR_TIMEOUT da correlare con una seconda IDS.",
    "cooperation": "La IDS può aggiornare dictionary e produrre REPORT dopo l’Observation. Un’IPS legge lo stato sulle richieste successive: non c’è blocco retroattivo. Le chiavi basate su client sono marcatori didattici falsificabili, non identità autenticate.",
}
PROBLEM_CONTEXT = {
    "ips": "Un gateway applicativo deve decidere la singola richiesta in linea: rifiutarla con una risposta locale oppure inoltrarla al servizio upstream.",
    "set-ip": "Un controllo di accesso valuta l’appartenenza a insiemi di stringhe o endpoint; alcuni casi modificano il SET e verificano l’effetto sulle richieste successive.",
    "urlset": "Un servizio pubblica percorsi ammessi o protetti; il controllo deve riferirsi alla rappresentazione URL/URI realmente osservata.",
    "dictionary": "Più regole condividono marcatori o contatori dimostrativi, distinguendo letture inline e aggiornamenti asincroni.",
    "ids": "Il servizio genera Observation che una regola IDS elabora dopo il percorso HTTP; il REPORT è evidenza asincrona, non la risposta del client.",
    "operators": "Un flusso applicativo può richiedere eventi in ordine, alternative o timeout; gli identificativi vanno confrontati esplicitamente.",
    "cooperation": "Una richiesta iniziale può essere inoltrata e osservata; una IDS aggiorna lo stato e un’IPS applica la decisione a una richiesta successiva.",
}
FLOW = {
    "ips": ("Richiesta HTTP", "IPS inline", "Risposta o upstream", "La richiesta attraversa la decisione IPS sincrona; la risposta ANSWER interrompe il forwarding."),
    "set-ip": ("Campo osservato", "Membership", "Match / no match", "L’insieme riceve un campo della richiesta o della connessione e la regola ne valuta l’appartenenza."),
    "urlset": ("URL/URI HTTP", "URLSET", "Risultato", "Il test mostra il valore effettivamente usato dalla policy; normalizzazione e query restano casi da qualificare."),
    "dictionary": ("Evento o richiesta", "Dictionary", "Decisione successiva", "Il dictionary condivide chiavi e valori fra regole; una sequenza di richieste non prova atomicità concorrente."),
    "ids": ("Observation", "IDS asincrona", "REPORT", "Una IDS osserva eventi e può produrre report; il report non è una risposta inline al client."),
    "operators": ("Evento iniziale", "ordine / alternativa", "evento seguente o scadenza", "La sequenza confronta ordine, alternative, identificativi e limiti di attesa."),
    "cooperation": ("IPS → backend", "IDS / stato condiviso", "IPS successiva", "La decisione IPS avviene su una richiesta successiva dopo l’aggiornamento osservato; niente blocco retroattivo."),
}
EXTRA_DIAGRAMS = {}  # Per-example inline diagrams below remain; no external SVG assets are distributed.


def e(s): return html.escape(str(s), quote=True)
def current_id(value):
    return value.replace('AR-', 'IPS-').replace('VR-', 'IDS-')
def curl(step, component):
    parts=["curl --noproxy '*' -i"]
    method=step.get("method", "GET")
    if method != "GET": parts += ["-X", method]
    if step.get("source_port"): parts += ["--local-port", '"${SOURCE_PORT}"']
    for key,value in step.get("headers",{}).items():
        value=str(value).replace("{run}", "${SESSION}")
        header=f"{key}: {value}"
        parts += ["-H", '"'+header+'"' if "${SESSION}" in header else shlex.quote(header)]
    if step.get("body") is not None:
        body=str(step['body']).replace("{run}", "${SESSION}")
        parts += ["--data-raw", '"'+body+'"' if "${SESSION}" in body else shlex.quote(body)]
    has_run="{run}" in step["path"]
    path=step["path"].replace("{run}", "${SESSION}")
    variable='${BACKEND_PORT}' if component=='backend' else '${DCSSF_PORT}'
    url=f"http://127.0.0.1:{variable}{path}"
    parts += [f'"{url}"']
    return " ".join(parts)

def manual_link(path):
    if path == "../labs/waf.html":
        return "../../../../reference/language/http-protection-test.html"
    if path.startswith(("../../reference/", "../reference/")):
        return "../../../../reference/" + path.split("reference/",1)[1]
    if path.startswith(("../labs/", "../../labs/")):
        return "../../" + path.split("labs/",1)[1]
    return path

def policy_context(case):
    policy_path=ROOT/case['fixture']
    source=policy_path.read_text(encoding='utf-8')
    step_paths={urllib.parse.urlsplit(step['path']).path for step in case.get('steps',[])}
    blocks=re.findall(r'(?ms)^DEFINE\s+(IPS|IDS)\s+"([^"\n]+)"[^\n]*\n(.*?)^;',source)
    related=[]
    for kind,name,body in blocks:
        if any(f'http.url is "{path}"' in body for path in step_paths):
            related.append((kind,name))
    snippet_names={(kind,name) for kind,name in re.findall(r'(?m)^DEFINE\s+(IPS|IDS)\s+"([^"\n]+)"',case['rule'])}
    active_names=sorted(set(related)|snippet_names)
    declared=re.findall(r'(?ms)^DEFINE\s+(?:SET|IPSET|URLSET|DICTIONARY)\b.*?;',source)
    used=sorted({name for declaration in declared for name in re.findall(r'\b(?:sx|cx|dx)_[A-Za-z0-9_]+\b',declaration)
                 if re.search(rf'\b{re.escape(name)}\b',case['rule']) or
                    any(re.search(rf'\b{re.escape(name)}\b',body) for kind,rule_name,body in blocks if (kind,rule_name) in related)})
    declarations=[]
    for declaration in declared:
        if any(re.search(rf'\b{re.escape(name)}\b',declaration) for name in used):
            declarations.append(declaration.strip())
    links='<code>'+e(', '.join(f'{kind} {name}' for kind,name in active_names))+'</code>' if active_names else '<em>nessuna regola con URL identico agli step</em>'
    shared=' '.join(f'<code>{e(item)}</code>' for item in declarations) if declarations else '<em>nessun SET/URLSET/DICTIONARY referenziato dallo snippet o dalle route coincidenti</em>'
    return f'<p><strong>Policy e dipendenze caricate:</strong> <code>{e(case["fixture"])}</code>. La sessione didattica carica tutte le dichiarazioni della policy di categoria. Regole della card o con URI degli step coincidente: {links}. Collezioni/dictionary referenziati: {shared}.</p>'

def explain_line(line):
    text=line.strip()
    if not text: return None
    if "TIMEOUT" in text: return "Imposta il limite d’inattività in secondi per questa istanza IDS."
    if "tcp.redirect" in text: return "Inoltra la richiesta al backend sintetico loopback."
    if "ANSWER" in text: return "Produce status e corpo locali; la richiesta corrente non è inoltrata."
    if "REPORT" in text: return "Emette il report asincrono indicato; non cambia la risposta HTTP già inviata."
    if "SET " in text: return "Aggiorna la chiave del dictionary condiviso."
    if "ADD " in text or "DEL " in text: return "Modifica l’insieme indicato per decisioni successive."
    if text.startswith("DEFINE "): return "Dichiara il costrutto e gli assegna il nome riportato."
    if text == ";": return "Chiude la dichiarazione della regola."
    if text.startswith("CONDITION"): return "Inizia l’espressione che deve corrispondere all’evento o alla richiesta."
    if text.startswith("ACTION"): return "Inizia l’azione eseguita dopo il match."
    if text.startswith("NEXT"): return "Apre la fase successiva della sequenza IDS."
    if text.startswith("DCSSFR "): return "Cattura il valore nell’istanza IDS per confrontarlo nei passi successivi."
    if text in {"AND", "OR", "OR ELSE"}: return "Applica l’operatore logico della IDS; l’effetto preciso è illustrato dal caso e resta soggetto alla qualificazione indicata."
    if text.startswith("(") or text == ")": return "Raggruppa una sottoespressione."
    if text.startswith(("http.","net.","obs.","dx_","cx_")): return "Predicato sull’observable o sullo stato condiviso indicato."
    return "Argomento della dichiarazione precedente; consultare la definizione completa della fixture per il contesto."

def exercise_diagram(case, category):
    steps=case.get('steps',[])
    path=urllib.parse.urlsplit(steps[0]['path']).path if steps else '/'
    labels=[f"{step.get('method','GET')} {urllib.parse.urlsplit(step['path']).path}" for step in steps]
    has_own_state_diagram=case['id'].startswith(('SET-','IP-')) or category=='dictionary'
    if (category in {'ids','operators','cooperation'} or len(steps)>1) and not has_own_state_diagram:
        width=max(820,180*len(labels)+190)
        boxes=[]
        for i,label in enumerate(labels):
            x=25+i*180
            boxes.append(f'<rect class="box" x="{x}" y="120" width="155" height="58" rx="8"/><text x="{x+77}" y="143" text-anchor="middle">{e(label[:22])}</text><text x="{x+77}" y="163" text-anchor="middle">evento {i+1}</text>')
            if i<len(labels)-1: boxes.append(f'<path class="arrow" d="M{x+155} 149 H{x+178}"/>')
        boxes += ['<text x="20" y="18">PRIMA · richiesta diretta</text><rect class="box" x="25" y="30" width="135" height="48" rx="8"/><text x="92" y="59" text-anchor="middle">client</text><path class="arrow" d="M160 54 H220"/><rect class="box" x="220" y="30" width="180" height="48" rx="8"/><text x="310" y="59" text-anchor="middle">backend</text>', '<text x="20" y="105">DOPO · richiesta attraverso DCSSF e osservazioni successive</text>']
        if category in {'ids','operators','cooperation'}:
            boxes += [f'<rect class="box" x="{width-170}" y="120" width="145" height="58" rx="8"/><text x="{width-97}" y="143" text-anchor="middle">REPORT / stato</text><text x="{width-97}" y="163" text-anchor="middle">dopo HTTP</text>',f'<path class="arrow" d="M{width-95} 92 V118"/>']
        alt=f"Sequenza specifica {case['id']}: " + ' poi '.join(labels) + ("; per IDS la risposta HTTP precede l’eventuale report asincrono." if category in {'ids','operators','cooperation'} else ".")
    elif case['id']=='SET-03':
        width=820
        width=820
        alt="Prima SET-03: client raggiunge direttamente il backend e il SET resta vuoto. Dopo: DCSSF inoltra la POST, una IDS aggiunge case03 al SET e la GET successiva legge la membership."
        boxes=['<text x="20" y="18">PRIMA</text><rect class="box" x="25" y="30" width="135" height="48" rx="8"/><text x="92" y="59" text-anchor="middle">client</text><path class="arrow" d="M160 54 H220"/><rect class="box" x="220" y="30" width="180" height="48" rx="8"/><text x="310" y="59" text-anchor="middle">backend</text><text x="430" y="59">sx_mutable = { }</text><text x="20" y="105">DOPO</text><rect class="box" x="25" y="120" width="155" height="52" rx="8"/><text x="102" y="151" text-anchor="middle">POST /add</text><path class="arrow" d="M180 146 H230"/><rect class="box" x="230" y="120" width="150" height="52" rx="8"/><text x="305" y="151" text-anchor="middle">DCSSF → backend</text><path class="arrow" d="M380 146 H430"/><rect class="box" x="430" y="120" width="165" height="52" rx="8"/><text x="512" y="151" text-anchor="middle">IDS: ADD case03</text><path class="arrow" d="M595 146 H630"/><text x="635" y="142">GET /add-check</text><text x="635" y="162">membro → deny</text>']
    elif case['id']=='SET-04':
        width=820
        alt="Prima SET-04: remove-me appartiene a sx_remove e la richiesta è negata. Dopo: POST /remove genera un’Observation; IDS elimina remove-me e la richiesta successiva raggiunge la route backend."
        boxes=['<text x="20" y="18">PRIMA · sx_remove = { remove-me }</text><rect class="box" x="25" y="30" width="135" height="48" rx="8"/><text x="92" y="59" text-anchor="middle">GET check</text><path class="arrow" d="M160 54 H230"/><rect class="box" x="230" y="30" width="165" height="48" rx="8"/><text x="312" y="59" text-anchor="middle">membership → deny</text><text x="20" y="105">DOPO · POST remove → IDS DEL → sx_remove = { }</text><rect class="box" x="25" y="120" width="155" height="52" rx="8"/><text x="102" y="151" text-anchor="middle">POST remove</text><path class="arrow" d="M180 146 H230"/><rect class="box" x="230" y="120" width="145" height="52" rx="8"/><text x="302" y="151" text-anchor="middle">IDS: DEL</text><path class="arrow" d="M375 146 H420"/><rect class="box" x="420" y="120" width="165" height="52" rx="8"/><text x="502" y="151" text-anchor="middle">GET check</text><path class="arrow" d="M585 146 H630"/><text x="635" y="151">non membro → route</text>']
    elif case['id'].startswith('SET-'):
        width=820
        parsed=urllib.parse.parse_qs(urllib.parse.urlsplit(steps[0]['path']).query)
        member=parsed.get('client',['valore assente'])[0]
        set_name='sx_empty' if case['id']=='SET-05' else 'sx_block'
        initial='{}' if set_name=='sx_empty' else '{ blocked }'
        alt=f"Prima {case['id']}: la richiesta client va direttamente al backend. Dopo: l’IPS verifica client={member} rispetto a {set_name}={initial} e decide risposta o inoltro."
        boxes=[f'<text x="20" y="18">PRIMA · accesso diretto</text><rect class="box" x="25" y="30" width="135" height="48" rx="8"/><text x="92" y="59" text-anchor="middle">client</text><path class="arrow" d="M160 54 H220"/><rect class="box" x="220" y="30" width="180" height="48" rx="8"/><text x="310" y="59" text-anchor="middle">backend</text><text x="420" y="59">{e(set_name)} = {e(initial)}</text><text x="20" y="105">DOPO · query client={e(member)}</text><rect class="box" x="25" y="120" width="145" height="52" rx="8"/><text x="97" y="151" text-anchor="middle">richiesta</text><path class="arrow" d="M170 146 H230"/><rect class="box" x="230" y="120" width="165" height="52" rx="8"/><text x="312" y="151" text-anchor="middle">membership</text><path class="arrow" d="M395 146 H440"/><rect class="box" x="440" y="120" width="190" height="52" rx="8"/><text x="535" y="151" text-anchor="middle">deny / backend</text>']
    elif case['id'].startswith('IP-'):
        width=820
        source=next((str(s['source_port']) for s in steps if s.get('source_port')), 'porta sorgente assegnata dal client')
        match=re.search(r'\b(sx_[A-Za-z0-9_]+)\b',case['rule'])
        set_name=match.group(1) if match else 'IPSET'
        decl=''
        if match:
            policy=(ROOT/case['fixture']).read_text(encoding='utf-8')
            found=re.search(rf'(?m)^DEFINE IPSET {re.escape(set_name)}\s*=\s*(.*?);',policy)
            decl=found.group(1) if found else ''
        shown=decl[:30] if decl else 'membro definito dalla regola'
        alt=f"Prima {case['id']}: la richiesta raggiunge direttamente il backend. Dopo: la regola confronta l’indirizzo sorgente e la porta {source} con {set_name} ({shown}) e sceglie la risposta configurata."
        boxes=[f'<text x="20" y="18">PRIMA</text><rect class="box" x="25" y="30" width="135" height="48" rx="8"/><text x="92" y="59" text-anchor="middle">client</text><path class="arrow" d="M160 54 H220"/><rect class="box" x="220" y="30" width="180" height="48" rx="8"/><text x="310" y="59" text-anchor="middle">backend</text><text x="20" y="105">DOPO · sorgente : {e(source)}</text><rect class="box" x="25" y="120" width="155" height="52" rx="8"/><text x="102" y="151" text-anchor="middle">indirizzo:porta</text><path class="arrow" d="M180 146 H230"/><rect class="box" x="230" y="120" width="180" height="52" rx="8"/><text x="320" y="151" text-anchor="middle">{e(set_name)}</text><path class="arrow" d="M410 146 H455"/><rect class="box" x="455" y="120" width="190" height="52" rx="8"/><text x="550" y="151" text-anchor="middle">match / no match</text>']
    elif category=='dictionary':
        width=820
        used=re.search(r'\b(dx_[A-Za-z0-9_]+)\s*\[\s*"([^"]+)"\s*\]',case['rule'])
        dictionary,key=used.groups() if used else ('dictionary','chiave')
        policy=(ROOT/case['fixture']).read_text(encoding='utf-8')
        declaration=re.search(rf'(?m)^DEFINE DICTIONARY {re.escape(dictionary)}\s*=\s*\{{(.*?)\}};',policy,re.S)
        initial='assente'
        if declaration:
            value=re.search(rf'"{re.escape(key)}"\s*:\s*([^,}}]+)',declaration.group(1))
            if value: initial=value.group(1).strip()
        mutation='lettura'
        action=re.search(r'\b(?:SET|ADD|DEL)\b[^\n]*',case['rule'])
        if action:
            mutation=action.group(0).strip()
        after='assente' if re.search(r'UNDEFINED',mutation) else (re.search(r'=\s*(.+)$',mutation).group(1).strip() if re.search(r'=\s*(.+)$',mutation) else ('modificato' if mutation!='lettura' else initial))
        alt=f"Prima {case['id']}: {dictionary}[{key}] = {initial}. Dopo: {mutation}; le regole successive leggono {after}."
        boxes=[f'<text x="20" y="18">PRIMA · memoria condivisa</text><rect class="box" x="25" y="30" width="230" height="48" rx="8"/><text x="140" y="59" text-anchor="middle">{e(dictionary)}[{e(key)}] = {e(initial)}</text><text x="20" y="105">DOPO · {e(mutation[:48])}</text><rect class="box" x="25" y="120" width="230" height="52" rx="8"/><text x="140" y="151" text-anchor="middle">{e(dictionary)}[{e(key)}] = {e(after)}</text><path class="arrow" d="M255 146 H310"/><rect class="box" x="310" y="120" width="205" height="52" rx="8"/><text x="412" y="151" text-anchor="middle">richiesta successiva</text><path class="arrow" d="M515 146 H560"/><text x="565" y="151">valore letto</text>']
    else:
        width=760
        alt=f"Prima {case['id']}: client invia {labels[0]} direttamente al backend. Dopo: la stessa richiesta passa da DCSSF e segue la regola IPS della fixture."
        boxes=['<rect class="box" x="20" y="32" width="140" height="52" rx="8"/><text x="90" y="63" text-anchor="middle">client</text><path class="arrow" d="M160 58 H250"/><rect class="box" x="250" y="32" width="190" height="52" rx="8"/><text x="345" y="63" text-anchor="middle">backend · prima</text>',f'<text x="345" y="105" text-anchor="middle">{e(labels[0][:34])}</text><rect class="box" x="20" y="137" width="140" height="52" rx="8"/><text x="90" y="168" text-anchor="middle">client</text><path class="arrow" d="M160 163 H230"/><rect class="box" x="230" y="137" width="130" height="52" rx="8"/><text x="295" y="168" text-anchor="middle">DCSSF · dopo</text><path class="arrow" d="M360 163 H430"/><rect class="box" x="430" y="137" width="190" height="52" rx="8"/><text x="525" y="168" text-anchor="middle">risposta / backend</text>']
    return f'<figure class="diagram exercise-flow"><svg viewBox="0 0 {width} {210 if len(steps)==1 and category not in {"ids","operators","cooperation"} else 195}" role="img" aria-label="{e(alt)}"><defs><marker id="arrow" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0 0 L10 4 L0 8z" fill="currentColor"/></marker></defs>{"".join(boxes)}</svg><figcaption>{e(alt)}</figcaption></figure>'

def curl_list(case, component):
    out=[]
    for index,step in enumerate(case.get('steps',[]),1):
        title=f"Richiesta {index}" if len(case.get('steps',[]))>1 else "Richiesta"
        out.append(f'<p><strong>{title} · {e(step.get("method","GET"))} {e(step["path"])}</strong></p><pre><code>{e(curl(step,component))}</code></pre>')
    return ''.join(out)

def card(case, category, port, result=None, run_id=""):
    steps=case.get('steps',[])
    expectation=f"<p><strong>Confronto da cercare:</strong> {e(case.get('expected',''))}</p>"
    direct=curl_list(case,'backend')
    proxied=curl_list(case,'va')
    explanation=''.join(f'<li><code>{e(line.strip())}</code> — {e(why)}</li>' for line in case['rule'].splitlines() if (why:=explain_line(line)))
    needs_report=category in {'ids','operators','cooperation'} or any('REPORT' in line for line in case['rule'].splitlines()) or any(step.get('wait_report') for step in steps)
    report_hint='Dopo le richieste, usa <code>observe --session "$SESSION" --wait 5</code>: mostra il report comparso senza cambiare la risposta HTTP già ricevuta.' if needs_report else 'Il corpo HTTP è prodotto da DCSSF o dal backend in linea; <code>observe --session "$SESSION"</code> mostra quali richieste hanno raggiunto il servizio.'
    observe_command='python3 tools/guided.py observe --session "$SESSION" --wait 5' if needs_report else 'python3 tools/guided.py observe --session "$SESSION"'
    if any(s.get('source_port') for s in steps):
        source_setup='SOURCE_PORT=$(python3 tools/guided.py port --session "$SESSION" --component source)\n'
        source_text=' Questo esercizio vincola anche la porta sorgente: il comando curl la imposta con <code>--local-port</code>.'
    else:
        source_setup=''
        source_text=''
    init=f'''cd labs/ars-examples
SESSION=$(python3 tools/guided.py prepare --category {e(category)} --id {e(case['id'])})
python3 tools/guided.py backend-start --session "$SESSION"
BACKEND_PORT=$(python3 tools/guided.py port --session "$SESSION" --component backend)
DCSSF_PORT=$(python3 tools/guided.py port --session "$SESSION" --component va)
{source_setup.rstrip()}'''.strip()
    policy_path='../../../../../labs/ars-examples/'+e(case['fixture'])
    rule_context=policy_context(case)
    category_rule_note=f"La sessione usa la policy completa <code>{e(case['fixture'])}</code>; la regola riportata qui è il frammento associato a questo esercizio. Gli altri percorsi della policy restano caricati."
    async_note="" if category=='ips' else (" La decisione IPS della singola richiesta avviene prima del forwarding; le Observation e gli eventuali REPORT sono effetti successivi." if category in {'ids','operators','cooperation','set-ip','dictionary'} else "")
    if category in {'set-ip','dictionary'}:
        state_visual=f'<p><strong>Stato da annotare:</strong> prima della sequenza: <code>{"sx_remove = { remove-me }" if case["id"]=="SET-04" else "insieme/dictionary iniziale dichiarato nella policy"}</code>; dopo l’azione riportata dalla regola, ripeti la richiesta di verifica e annota membership o valore letto. Non dedurre atomicità da questa prova sequenziale.</p>'
    else: state_visual=''
    variant=case.get('variant','')
    if case['id']=='SET-04':
        variant="Ripeti la prima richiesta con <code>client=altro</code> e confronta il comportamento con il vincolo <code>client is \"remove-me\"</code> nella regola IDS. Osserva il report e la richiesta di verifica senza presumere una mutazione."
    elif variant.strip()=="Ripetere il caso negativo cambiando un solo campo.":
        first=steps[0] if steps else {'path':'/','method':'GET'}
        p=urllib.parse.urlsplit(first['path'])
        if p.query:
            variant=f"Ripeti la prima richiesta cambiando un solo valore della query (<code>{e(p.query)}</code>); confronta la decisione e non cambiare contemporaneamente path o metodo."
        elif first.get('headers'):
            key=next(iter(first['headers']))
            variant=f"Ripeti la prima richiesta cambiando soltanto l’header <code>{e(key)}</code>; osserva se la condizione continua a corrispondere."
        elif first.get('method','GET') in {'GET','POST'}:
            other='POST' if first.get('method','GET')=='GET' else 'GET'
            variant=f"Ripeti la prima richiesta con il solo metodo cambiato in <code>{other}</code>; confronta risposta e percorso."
        else:
            variant="Ripeti la prima richiesta cambiando soltanto l’ultimo segmento del path; osserva se la condizione esatta continua a corrispondere."
    return f'''<article class="challenge micro" id="{e(case['id'])}">
<h3>{e(case['id'])} · {e(case['title'])}</h3>
<section><h4>1 — Il problema concreto</h4><p>{e(case['goal'])} In un servizio aziendale, questo controllo separa ciò che il gateway deve rifiutare, riconoscere o inoltrare.</p><p><strong>Obiettivo:</strong> osservare il comportamento senza DCSSF e poi isolare l’effetto della regola.</p></section>
<section><h4>2 — Come funziona prima della protezione</h4><p>Il client raggiunge direttamente il servizio sintetico, senza una decisione DCSSF.</p>{exercise_diagram(case,category)}</section>
<section><h4>3 — Avviamo il server</h4><p>Apri un terminale e mantienilo per tutta l’esercitazione: le variabili <code>SESSION</code>, <code>BACKEND_PORT</code> e <code>DCSSF_PORT</code> restano così disponibili. Il servizio accetta connessioni soltanto da loopback. La porta backend viene assegnata all’avvio e comunicata dal comando seguente.{source_text}</p><pre><code>{e(init)}</code></pre><p>Attendi la riga <code>BACKEND_READY 127.0.0.1:…</code>. Se la porta è occupata, interrompi qui: il launcher segnala il conflitto e non termina processi estranei.</p></section>
<section><h4>4 — Proviamo il servizio direttamente</h4><p>Esegui queste richieste verso il backend. Il servizio sintetico risponde con JSON che riporta percorso e metodo e registra ogni richiesta ricevuta: questo mostra che, senza DCSSF, il backend non applica la regola del gateway.</p>{direct}<p>Annota status, corpo e percorso mostrato dal backend. Per sequenze, conserva l’ordine indicato.</p></section>
<section><h4>5 — Introduciamo la regola ARS</h4><p>{category_rule_note} {e(case['goal'])}</p><details><summary>Apri il frammento completo della policy</summary><pre><code>{e(case['rule'])}</code></pre></details>{rule_context}</section>
<section><h4>6 — Avviamo DCSSF</h4><p>Avvia il gateway dalla stessa shell. La modalità guidata prepara l’ambiente e restituisce <code>DCSSF_READY</code> quando il listener locale e la regola di prova rispondono. Il backend rimane su loopback; i dettagli del container sono nella guida tecnica del laboratorio.</p><pre><code>python3 tools/guided.py dcssf-start --session "$SESSION"</code></pre><p>Se il comando segnala un errore, non proseguire con le richieste: conserva il messaggio, poi esegui il cleanup.</p></section>
<section><h4>7 — Ripetiamo la prova attraverso DCSSF</h4><p>Ripeti le stesse richieste, cambiando soltanto la porta di destinazione. Cerca i risultati descritti nel confronto; per le varianti senza un esito fissato, registra ciò che osservi.</p>{proxied}{expectation}<p>{report_hint}</p><pre><code>{observe_command}</code></pre></section>
<section><h4>8 — Comprendiamo il funzionamento</h4><p>{e(PROBLEM_CONTEXT[category])}{async_note}</p>{state_visual}<ol class="micro-explanation">{explanation}</ol><p>La condizione determina quando la regola si applica; l’azione produce la risposta, l’inoltro o l’aggiornamento dichiarato. Confronta il corpo visto dal client con i percorsi che il backend registra.</p></section>
<section><h4>9 — Facciamo una piccola variazione</h4><p>{variant} Cambia un solo elemento alla volta, poi ripeti la richiesta attraverso DCSSF. Se una regola più generale della stessa fixture può intercettare il percorso, annota anche quel risultato: la policy di categoria rimane caricata per intero.</p></section>
<section><h4>10 — Cleanup completo</h4><p>Chiudi solo le risorse create per questa sessione; il comando verifica l’appartenenza prima di fermare DCSSF e backend e controlla che le porte siano libere. Se vuoi consultare report e richieste, esegui prima <code>observe</code>.</p><pre><code>python3 tools/guided.py cleanup --session "$SESSION"</code></pre><p>La riga <code>PORTS_FREE</code> conferma che le porte della sessione sono libere. Passa poi all’esercizio successivo con una nuova sessione.</p><p><strong>{'Test del linguaggio correlato' if case['lab'] == '../labs/waf.html' else 'Laboratorio professionale correlato'}:</strong> <a href="{e(manual_link(case['lab']))}">approfondisci</a>.</p></section>
</article>'''

def page(category,cases,catalog,results,run_id):
    name=LABELS[category]; first,second,third,alt=FLOW[category]
    spec=catalog['categories'][category]
    svg=f'''<div class="diagram" id="category-architecture"><svg viewBox="0 0 760 132" role="img" aria-label="{e(alt)}"><defs><marker id="arrow" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0 0 L10 4 L0 8z" fill="currentColor"/></marker></defs><rect class="box" x="12" y="32" width="190" height="58" rx="9"/><text x="107" y="67" text-anchor="middle">{e(first)}</text><path class="arrow" marker-end="url(#arrow)" d="M202 61 H282"/><rect class="box" x="282" y="32" width="190" height="58" rx="9"/><text x="377" y="67" text-anchor="middle">{e(second)}</text><path class="arrow" marker-end="url(#arrow)" d="M472 61 H552"/><rect class="box" x="552" y="32" width="196" height="58" rx="9"/><text x="650" y="67" text-anchor="middle">{e(third)}</text></svg><p><strong>Alternativa testuale:</strong> {e(alt)}</p></div>'''
    links=' · '.join(f'<a href="{c}.html">{e(LABELS[c])}</a>' for c in ORDER)
    body='\n'.join(card(c,category,spec['va_port'],results.get(c['id']),run_id) for c in cases)
    return f'''<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="Esercitazioni pratiche {e(name)}: prova diretta, protezione e confronto"><title>{e(name)} · Esercitazioni ARS · Manuale III</title><link rel="stylesheet" href="../../../assets/manual.css"><script defer src="../../../assets/manual.js"></script></head><body data-root="../../.."><header class="topbar"><button id="menu" class="mobile-menu">☰</button><a class="brand" href="../../../index.html">DCSSF <span>Manuale III</span></a><div class="top-actions"><input id="site-search" class="searchbox" type="search" placeholder="Cerca nel manuale…"><button id="theme">Tema</button><button onclick="print()">Stampa</button></div><div id="search-results" class="search-results"></div></header><div class="layout"><nav id="sidebar" class="sidebar"></nav><main class="content"><div class="crumb">Manuale III · Capitolo 3 · Prima applicazione web · Biblioteca ARS · {e(LABELS[category])}</div><h1>{e(name)}</h1><p class="lead">{e(alt)} Qui ogni esercizio parte da una richiesta diretta e confronta il comportamento dopo l’introduzione della regola.</p>{svg}{EXTRA_DIAGRAMS.get(category, '')}<p><strong>Prima di iniziare:</strong> la sessione usa la policy completa della categoria; ogni regola è associata a un URL specifico. L’esercizio indica i percorsi da provare e i risultati da osservare. Mantieni aperto un solo terminale per conservare le variabili di sessione.</p><p><strong>Altri capitoli:</strong> {links} · <a href="index.html">indice</a> · <a href="qualification.html">appendice tecnica per docenti: evidenze e risultati</a> · <a href="../../../labs/index.html">laboratori professionali</a></p>{body}<nav id="chapter-nav"></nav></main></div></body></html>'''

def qualification_page(catalog,evidence):
    # The archived runtime evidence keeps the IDs used by the original run.
    # Catalog presentation IDs use the IPS/IDS terminology, so map labels only;
    # statuses and observations still come verbatim from the archived evidence.
    results={current_id(item['id']):item for item in evidence['results']}
    category_rows=[]
    for category in ORDER:
        subset=[c for c in catalog['examples'] if c['category']==category]
        passed=sum(results[c['id']]['status']=='PASS' for c in subset)
        skipped=sum(results[c['id']]['status']=='SKIP' for c in subset)
        category_rows.append(f'<tr><th><a href="{category}.html">{e(LABELS[category])}</a></th><td>{len(subset)}</td><td>{passed}</td><td>{skipped}</td><td>0</td><td>0</td></tr>')
    rows=[]
    for case in catalog['examples']:
        item=results[case['id']]
        status='RUNTIME QUALIFIED' if item['status']=='PASS' else 'PROBE EXECUTED — ORACLE PENDING' if item['status']=='SKIP' else item['status']
        detail=item.get('detail','')
        if item['status']=='SKIP' and ': ' in detail: detail=detail.split(': ',1)[1]
        rows.append(f'<tr><th><a href="{case["category"]}.html#{e(case["id"])}">{e(case["id"])}</a></th><td>{e(LABELS[case["category"]])}</td><td>{e(status)}</td><td><code>{e(detail)}</code></td></tr>')
    evidence_link='../../../../../docs/qualification/ARS-77-EVIDENCE.json'
    return f'''<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="Matrice per ID della qualificazione runtime della biblioteca ARS"><title>Qualificazione runtime · Biblioteca ARS · Manuale III</title><link rel="stylesheet" href="../../../assets/manual.css"><script defer src="../../../assets/manual.js"></script></head><body data-root="../../.."><header class="topbar"><button id="menu" class="mobile-menu">☰</button><a class="brand" href="../../../index.html">DCSSF <span>Manuale III</span></a><div class="top-actions"><input id="site-search" class="searchbox" type="search" placeholder="Cerca nel manuale…"><button id="theme">Tema</button><button onclick="print()">Stampa</button></div><div id="search-results" class="search-results"></div></header><div class="layout"><nav id="sidebar" class="sidebar"></nav><main class="content"><div class="crumb">Manuale III · Capitolo 3 · Prima applicazione web · Biblioteca ARS · qualificazione</div><h1>Qualificazione runtime dei 77 micro-esempi</h1><p class="lead">Run <code>{e(evidence['run_id'])}</code> · immagine <code>{e(evidence['image'])}</code> · {e(evidence['counts']['PASS'])} PASS, {e(evidence['counts']['FAIL'])} FAIL, {e(evidence['counts']['SKIP'])} SKIP, {e(evidence['counts']['BLOCKED'])} BLOCKED · exit 0.</p><p>RUNTIME QUALIFIED indica che gli assert HTTP, body, backend e report previsti dal caso sono stati superati in questa esecuzione. PROBE EXECUTED — ORACLE PENDING indica che il traffico è stato inviato e le osservazioni sono riportate qui, ma non esiste un criterio approvato per classificarne l’esito come PASS o FAIL.</p><p><a href="{e(evidence_link)}">JSON originale della run</a> — evidenza operatore da cui è stata costruita questa matrice.</p><div class="diagram"><svg viewBox="0 0 760 145" role="img" aria-label="62 casi qualificati e 15 probe osservati senza oracolo approvato"><rect class="box" x="65" y="35" width="270" height="70" rx="10"/><rect class="box" x="425" y="35" width="270" height="70" rx="10"/><text x="200" y="65" text-anchor="middle">62 · RUNTIME QUALIFIED</text><text x="200" y="87" text-anchor="middle">assert previsti superati</text><text x="560" y="65" text-anchor="middle">15 · ORACLE PENDING</text><text x="560" y="87" text-anchor="middle">osservazioni, non PASS</text></svg><p><strong>Alternativa testuale:</strong> 62 esempi hanno superato i controlli previsti; altri 15 sono stati eseguiti ma restano senza oracolo.</p></div><h2>Riepilogo per categoria</h2><div class="table-wrap"><table><thead><tr><th>Categoria</th><th>ID</th><th>Qualified</th><th>Probe</th><th>Fail</th><th>Blocked</th></tr></thead><tbody>{''.join(category_rows)}</tbody></table></div><h2>Matrice per ID</h2><div class="table-wrap"><table><thead><tr><th>ID</th><th>Categoria</th><th>Stato</th><th>Osservazione / risultato</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div><h2>Lettura dei risultati</h2><ul><li><strong>IPS:</strong> l’ordine delle regole specifiche e generali, risposte inline e forwarding hanno superato gli assert dei casi qualificati. IPS-08 resta probe: HTTP 202, marker <code>IPS-08-PRESENT</code>, backend delta 0.</li><li><strong>SET/IPSET:</strong> SET-03/04 superano la mutazione via IDS seguita dalla verifica successiva; 5 probe IPSET rimangono senza oracolo, anche se i body osservati identificano diversi match e un caso senza risposta. Non dedurre il comportamento porta omessa contro <code>:*</code> da questi SKIP.</li><li><strong>URLSET e query:</strong> i casi qualificati superano gli assert previsti. URL-07 osserva backend <code>/ex/url/query</code>, request-target con <code>q=a%2Fb</code> e query decodificata <code>a/b</code>; URL-02/04/08 restano probe.</li><li><strong>DICTIONARY:</strong> le sequenze qualificate superano gli assert. DICT-03 osserva il marker <code>DICT-03-ABSENT</code> ma resta senza oracolo.</li><li><strong>IDS/operatori:</strong> i casi qualificati, inclusi i rami OR ELSE corretti, superano i relativi assert. OP-04/05 riportano <code>OP-04-AND</code>/<code>OP-05-AND</code>; OP-11 osserva il report con run ID. Questi tre probe non hanno oracolo.</li><li><strong>Cooperazione:</strong> le correlazioni e decisioni successive qualificate superano gli assert. CO-11 ha osservato 12 risposte inline <code>CO-11-INCREMENT</code> e il marker <code>CO-11-COUNT-12</code>; resta SKIP perché la concorrenza read-modify-write non ha un oracolo atomico approvato.</li></ul><p>I collegamenti ai laboratori professionali sono nelle schede di categoria e nelle singole card; la suite dei 77 micro-esempi non sostituisce le qualificazioni distinte dei laboratori enterprise.</p><p><a href="index.html">Torna all’indice della biblioteca</a></p></main></div></body></html>'''

def main():
    catalog=json.loads((ROOT/'catalog.json').read_text(encoding='utf-8'))
    evidence=json.loads(EVIDENCE.read_text(encoding='utf-8'))
    cases_by_id={case['id']:case for case in catalog['examples']}
    results={current_id(item['id']):item for item in evidence['results']}
    if set(cases_by_id)!=set(results):
        raise SystemExit('qualification evidence IDs do not exactly match the catalog')
    if not evidence.get('complete') or evidence.get('counts')!={'PASS':62,'FAIL':0,'SKIP':15,'BLOCKED':0}:
        raise SystemExit('qualification evidence does not match the approved 62/0/15/0 completed run')
    # The catalog is the single source. Remove generated copies from the former
    # chapter-9 location and the earlier Manual-II location.
    if LEGACY_DEST.exists():
        shutil.rmtree(LEGACY_DEST)
    if LEGACY_LANDING.exists():
        LEGACY_LANDING.unlink()
    old_reference_copy = PROJECT_ROOT / "manual" / "reference" / "language" / "ars-examples"
    old_reference_landing = PROJECT_ROOT / "manual" / "reference" / "language" / "ars-examples.html"
    if old_reference_copy.exists():
        shutil.rmtree(old_reference_copy)
    if old_reference_landing.exists():
        old_reference_landing.unlink()
    DEST.mkdir(parents=True,exist_ok=True)
    for category in ORDER:
        cases=[c for c in catalog['examples'] if c['category']==category]
        (DEST/f'{category}.html').write_text(page(category,cases,catalog,results,evidence['run_id']),encoding='utf-8')
    (DEST/'qualification.html').write_text(qualification_page(catalog,evidence),encoding='utf-8')
    cards=''.join(f'<li><a href="{c}.html">{e(LABELS[c])}</a> — {sum(1 for x in catalog["examples"] if x["category"]==c)} esempi</li>' for c in ORDER)
    index=f'''<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="Indice progressivo dei {len(catalog["examples"])} micro-esempi ARS"><title>Biblioteca dei micro-esempi ARS · Manuale III</title><link rel="stylesheet" href="../../../assets/manual.css"><script defer src="../../../assets/manual.js"></script></head><body data-root="../../.."><header class="topbar"><button id="menu" class="mobile-menu">☰</button><a class="brand" href="../../../index.html">DCSSF <span>Manuale III</span></a><div class="top-actions"><input id="site-search" class="searchbox" type="search" placeholder="Cerca nel manuale…"><button id="theme">Tema</button><button onclick="print()">Stampa</button></div><div id="search-results" class="search-results"></div></header><div class="layout"><nav id="sidebar" class="sidebar"></nav><main class="content"><div class="crumb">Manuale III · Capitolo 3 · Prima applicazione web · Biblioteca ARS</div><h1>Biblioteca progressiva ARS: {len(catalog["examples"])} micro-esempi</h1><p class="lead">Sette capitoli indipendenti portano da regole IPS semplici a insiemi, stato condiviso, sequenze IDS e cooperazione IPS/IDS.</p><div class="diagram"><svg viewBox="0 0 760 135" role="img" aria-label="Progressione dai match HTTP alle policy cooperative"><defs><marker id="arrow" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0 0 L10 4 L0 8z" fill="currentColor"/></marker></defs><rect class="box" x="8" y="35" width="150" height="60" rx="8"/><text x="83" y="70" text-anchor="middle">IPS</text><path class="arrow" marker-end="url(#arrow)" d="M158 65 H208"/><rect class="box" x="208" y="35" width="150" height="60" rx="8"/><text x="283" y="70" text-anchor="middle">SET / URLSET</text><path class="arrow" marker-end="url(#arrow)" d="M358 65 H408"/><rect class="box" x="408" y="35" width="150" height="60" rx="8"/><text x="483" y="70" text-anchor="middle">Dictionary / IDS</text><path class="arrow" marker-end="url(#arrow)" d="M558 65 H608"/><rect class="box" x="608" y="35" width="144" height="60" rx="8"/><text x="680" y="70" text-anchor="middle">Cooperazione</text></svg><p><strong>Alternativa testuale:</strong> la progressione va dalla decisione inline verso strutture, correlazione asincrona e mitigazioni successive.</p></div><p><a href="qualification.html">Appendice tecnica per docenti: evidenze di qualificazione e osservazioni per ID</a>.</p><h2>Percorso</h2><ol>{cards}</ol><p>Ogni scheda contiene i comandi da eseguire nello stesso terminale: avvio del servizio, prova diretta, avvio di DCSSF, ripetizione della prova e cleanup.</p><p>Le fixture sono isolate per categoria: non caricare tutte le policy insieme. <a href="../../../labs/dcssf-011-guided/index.html">LAB-06 guidato</a> mostra un caso enterprise WAF→IDS→IPS già qualificato separatamente dall’operatore.</p></main></div></body></html>'''
    (DEST/'index.html').write_text(index,encoding='utf-8')
    print(f'Rendered 9 Manual III library pages; {len(catalog["examples"])} guided exercise cards.')
if __name__=='__main__': main()
