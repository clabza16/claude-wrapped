#!/usr/bin/env python3
"""Claude Wrapped — mide tu año con Claude Code y arma tu página.

Lee SOLO tu computador (nada se envía a ningún lado):
  ~/.claude/projects/**/*.jsonl   conversaciones de Claude Code (app de escritorio y terminal)
  ~/.claude/history.jsonl         tus mensajes más antiguos

Uso (la plantilla se toma de la misma carpeta del script):
  python3 claude_wrapped.py --salida ~/claude-wrapped/mi-wrapped.html \
      --firma "@tucuenta" --genero m|f --nombre "carpeta=Nombre bonito" ...

Escribe también datos.json (lo que se puso en la página) para revisarlo.
"""
import argparse, collections, datetime, glob, json, math, os, re, sys


HOME = os.path.expanduser("~/.claude")
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
MES3 = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

# herramientas internas de la app: no son conectores
INTERNOS = re.compile(r"^(ccd_|terminal$|visualize$|Claude_Browser$|computer-use$|mcp-registry$|scheduled-tasks$|easel$|Claude_Preview$|plugin_)")
# conectores conocidos por nombre de servidor
NOMBRE_SERVIDOR = {
    "claude-in-chrome": ("Chrome", "Navegador"), "gmail": ("Gmail", "Correo"), "playwright": ("Playwright", "Navegador de pruebas"),
    "notion": ("Notion", "Notas y documentos"), "slack": ("Slack", "Mensajes"), "github": ("GitHub", "Código"),
    "notebooklm": ("NotebookLM", "Cuadernos"), "figma": ("Figma", "Diseño"), "linear": ("Linear", "Tareas"),
    "supabase": ("Supabase", "Base de datos"), "vercel": ("Vercel", "Sitios web"), "stripe": ("Stripe", "Pagos"),
}
# conectores con nombre de código (claude.ai): se reconocen por sus herramientas
POR_HERRAMIENTA = [
    (r"respond_to_event|suggest_time|list_calendars|freebusy", ("Calendario", "Google Calendar")),
    (r"search_threads|get_thread|create_draft|label_thread", ("Gmail", "Correo")),
    (r"search_files|read_file_content|download_file_content|list_recent_files", ("Drive", "Google Drive")),
    (r"^notion-", ("Notion", "Notas y documentos")),
    (r"execute_sql|apply_migration|list_tables", ("Supabase", "Base de datos")),
    (r"list_deployments|get_deployment|deploy_to_vercel|get_project_domain", ("Vercel", "Sitios web")),
    (r"get_meetings|get_meeting_transcript|search_meetings", ("Granola", "Notas de reuniones")),
    (r"generate_image|generate_video|soul_|higgs", ("Higgsfield", "Imágenes y video")),
    (r"getJiraIssue|searchConfluence", ("Atlassian", "Jira y Confluence")),
    (r"slack_", ("Slack", "Mensajes")),
    (r"create_file|copy_file", ("Drive", "Google Drive")),
]
HERRAMIENTA_HUMANA = {"Bash": "Terminal", "Read": "Leer archivos", "Edit": "Editar", "Write": "Escribir archivos",
                      "WebSearch": "Buscar en la web", "WebFetch": "Leer páginas", "Agent": "Subagentes", "Task": "Subagentes",
                      "Grep": "Buscar en código", "Glob": "Buscar archivos", "TodoWrite": "Lista de tareas", "NotebookEdit": "Notebooks"}
STOP = set("""de la que el en y a los se del las un por con no una su para es al lo como más o pero sus le ya si me mi este esta eso esa
hay todo cuando muy sin sobre también hasta donde desde todos nos durante uno ni contra ese mí qué te ti tu tus él ella hace son ser fue
hacer quiero puedes tengo the to and of is sea cómo dónde así bien está esto algo cosas ahora necesito forma entonces cada puede tiene
igual debe poder estoy tener paso tenemos solo tienes dame mejor tipo otro nuevo mismo creo haz favor para https http image clear todas
porque pero sería quiero hola dale listo okay gracias """.split())


def ts_iso(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone()


def fecha(d):
    return f"{d.day} de {MESES[d.month - 1]}"


def texto_usuario(d):
    """Texto que escribió la persona, o None. 'INT' si fue una interrupción, 'CLEAR' si fue /clear."""
    if d.get("isMeta") or d.get("isSidechain"):
        return None
    c = d.get("message", {}).get("content")
    if isinstance(c, str):
        t = c
    elif isinstance(c, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return None
        t = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
    else:
        return None
    t = t.strip()
    if "<command-name>/clear</command-name>" in t:
        return "CLEAR"
    if not t or t.startswith("<") or t.startswith("Caveat:") or t.startswith("This session is being continued"):
        return None
    if t.startswith("[Request interrupted"):
        return "INT"
    return t


class Alias(dict):
    """Renombres: acepta el nombre técnico o el que muestra el resumen, sin importar mayúsculas."""
    def __init__(self, pares):
        super().__init__()
        self.usados = set()
        for k, v in pares.items():
            self[self.norm(k)] = (k, v)

    @staticmethod
    def norm(x):
        return re.sub(r"[\s_\-/]+", " ", str(x)).strip().lower()

    def buscar(self, *claves):
        for c in claves:
            if c is not None and self.norm(c) in self:
                k, v = dict.__getitem__(self, self.norm(c))
                self.usados.add(k)
                return v
        return None


def medir(anio, alias_proy, alias_con, alias_skill):
    prompts = []            # (fecha, carpeta, texto, sesión)
    sesiones = {}           # id -> tiempos
    interrupciones = clears = 0
    herramientas = collections.Counter()
    tool_uso = collections.defaultdict(list)   # nombre -> [(fecha, sesión)]
    skill_uso = collections.defaultdict(list)
    servidor_tools = collections.defaultdict(set)
    servidor_n = collections.Counter()
    subagentes = 0
    tokens_out = 0
    vistos = set()
    sesion_tools = collections.defaultdict(list)

    for f in glob.glob(os.path.join(HOME, "projects", "**", "*.jsonl"), recursive=True):
        sub = os.sep + "subagents" + os.sep in f
        for line in open(f, errors="ignore"):
            if '"type":"user"' not in line and '"type":"assistant"' not in line:
                continue
            try:
                d = json.loads(line)
                dt = ts_iso(d["timestamp"])
            except Exception:
                continue
            if dt.year != anio:
                continue
            sid = d.get("sessionId")
            if not sub and sid:
                sesiones.setdefault(sid, []).append(dt)
            if d.get("type") == "assistant":
                m = d.get("message", {})
                mid = m.get("id")
                if mid and mid not in vistos:
                    vistos.add(mid)
                    tokens_out += (m.get("usage") or {}).get("output_tokens", 0) or 0
                for b in m.get("content") or []:
                    if not (isinstance(b, dict) and b.get("type") == "tool_use"):
                        continue
                    n = b.get("name", "")
                    inp = b.get("input") or {}
                    herramientas[n] += 1
                    if n in ("Agent", "Task"):
                        subagentes += 1
                    if n == "Skill":
                        sk = str(inp.get("skill", "?")).split(":")[-1]
                        skill_uso[sk].append((dt, sid))
                    elif n.startswith("mcp__"):
                        partes = n.split("__")
                        srv, tool = partes[1], (partes[2] if len(partes) > 2 else "")
                        if not INTERNOS.match(srv):
                            servidor_tools[srv].add(tool)
                            servidor_n[srv] += 1
                    elif n in HERRAMIENTA_HUMANA:
                        tool_uso[HERRAMIENTA_HUMANA[n]].append((dt, sid))
            elif not sub:
                r = texto_usuario(d)
                if r == "INT":
                    interrupciones += 1
                elif r == "CLEAR":
                    clears += 1
                elif r:
                    prompts.append((dt, d.get("cwd") or "", r, sid))

    # mensajes antiguos (antes del primer registro de conversación)
    primero = min((p[0] for p in prompts), default=None)
    hist = os.path.join(HOME, "history.jsonl")
    if os.path.exists(hist):
        for line in open(hist, errors="ignore"):
            try:
                d = json.loads(line)
                dt = datetime.datetime.fromtimestamp(d["timestamp"] / 1000).astimezone()
            except Exception:
                continue
            if dt.year != anio or (primero and dt >= primero):
                continue
            t = (d.get("display") or "").strip()
            if not t:
                continue
            if t.startswith("/clear"):
                clears += 1
                continue
            prompts.append((dt, d.get("project") or "", t, d.get("sessionId") or ("h" + dt.strftime("%Y%m%d%H"))))
    prompts.sort(key=lambda p: p[0])
    if len(prompts) < 20:
        sys.exit("Encontré muy pocos mensajes de este año en ~/.claude. ¿Usas Claude Code en este computador?")

    D = {"anio": anio}
    total = len(prompts)
    D["mensajes"] = total
    D["palabras"] = sum(len(p[2].split()) for p in prompts)
    convs = set(p[3] for p in prompts if p[3]) | set(sesiones)
    D["conversaciones"] = len(convs)
    activo = 0.0
    larga = 0.0
    for tl in sesiones.values():
        tl.sort()
        a = sum((y - x).total_seconds() for x, y in zip(tl, tl[1:]) if (y - x).total_seconds() < 600)
        activo += a
        larga = max(larga, a)
    D["minutos"] = int(activo // 60)
    D["horas"] = int(round(activo / 3600))
    D["diasSinDormir"] = max(1, round(activo / 86400))
    p0 = prompts[0]
    dias_desde = max(1, (prompts[-1][0].date() - p0[0].date()).days + 1)
    v = len(convs) / dias_desde
    D["convPorDia"] = (f"Casi {math.ceil(v)} por día" if v - int(v) >= .6 else f"Unas {max(1, round(v))} por día") if v >= 1 else f"Una cada {round(1 / v)} días"
    D["primer"] = {"fecha": fecha(p0[0]), "hora": p0[0].strftime("%H:%M"), "mes": MESES[p0[0].month - 1],
                   "txt": re.sub(r"\s+", " ", p0[2])[:140]}
    m0, m1 = p0[0].month, prompts[-1][0].month
    D["meses"] = [MES3[m0 - 1], MES3[(m0 + m1) // 2 - 1], MES3[m1 - 1]] if m1 - m0 >= 2 else [MES3[m0 - 1], MES3[m1 - 1]]

    # proyectos (carpeta de trabajo)
    casa = os.path.expanduser("~")
    _raices = {}

    def raiz(c):
        """Sube hasta la carpeta del proyecto (la que tiene .git); si no hay, deja la carpeta tal cual."""
        if c in _raices:
            return _raices[c]
        d, r = c, c
        while d and d != casa and d != "/":
            if os.path.exists(os.path.join(d, ".git")):
                r = d
                break
            d = os.path.dirname(d)
        _raices[c] = r
        return r

    def proyecto(cwd):
        c = re.sub(r"/\.claude/worktrees/[^/]+.*", "", cwd)
        if not c or c.startswith("/private") or c.startswith("/tmp") or "scratchpad" in c:
            return None
        if c.rstrip("/") == casa:
            return "Carpeta personal"
        n = os.path.basename(raiz(c.rstrip("/")))
        bonito = (n.replace("_", " ").replace("-", " ").capitalize()) if n == n.lower() else n
        return alias_proy.buscar(n, bonito) or bonito
    cp = collections.Counter(x for x in (proyecto(p[1]) for p in prompts) if x)
    D["proyectos"] = [[n, v] for n, v in cp.most_common(5)]

    # conectores
    con = collections.Counter()
    desc = {}
    origen = {}
    desconocidos = []
    for srv, n in servidor_n.items():
        nombre = None
        low = srv.lower()
        for k, val in NOMBRE_SERVIDOR.items():
            if k in low:
                nombre = val
        if not nombre:
            tools = " ".join(servidor_tools[srv])
            for pat, val in POR_HERRAMIENTA:
                if re.search(pat, tools):
                    nombre = val
                    break
        if not nombre:
            pref = collections.Counter(t.split("_")[0] for t in servidor_tools[srv]).most_common(1)
            nombre = (srv if not re.match(r"^[0-9a-f]{8}-", srv) else f"Conector {len(desconocidos) + 1}", "Conector propio")
            desconocidos.append(srv)
        nuevo = alias_con.buscar(srv, nombre[0])
        if nuevo:
            nombre = (nuevo, nombre[1])
        con[nombre[0]] += n
        desc[nombre[0]] = nombre[1]
        origen.setdefault(nombre[0], []).append(srv)
    D["conectores"] = [[n, v, desc[n]] for n, v in con.most_common(5)]
    D["nConectores"] = str(len(con))
    D["conectoresOrigen"] = {n: {s: sorted(servidor_tools[s])[:6] for s in origen[n]} for n, _, _ in D["conectores"]}

    # hora y día favoritos
    h24 = collections.Counter(p[0].hour for p in prompts)
    D["horas24"] = [h24.get(h, 0) for h in range(24)]
    hf = max(range(24), key=lambda h: h24.get(h, 0))
    D["horaFavNum"] = hf
    D["horaFav"] = f"{hf:02d}:00"
    D["momentoDia"] = "de madrugada" if hf < 6 else "de mañana" if hf < 12 else "de tarde" if hf < 20 else "de noche"
    D["diaFav"] = DIAS[collections.Counter(p[0].weekday() for p in prompts).most_common(1)[0][0]]
    noche = sum(h24.get(h, 0) for h in range(0, 5))
    D["noche"] = noche

    # racha
    dias = sorted(set(p[0].date() for p in prompts))
    best, cur, ini, bini, bfin = 1, 1, dias[0], dias[0], dias[0]
    for a, b in zip(dias, dias[1:]):
        if (b - a).days == 1:
            cur += 1
        else:
            cur, ini = 1, b
        if cur > best:
            best, bini, bfin = cur, ini, b
    D["racha"] = {"dias": best, "desde": fecha(bini), "hasta": fecha(bfin)}
    D["diasActivos"] = len(dias)

    # datos curiosos
    porDia = collections.Counter(p[0].date() for p in prompts)
    rd, rn = porDia.most_common(1)[0]
    largo = max(prompts, key=lambda p: len(p[2].split()))
    madrug = [p for p in prompts if p[0].hour < 6]
    tarde = max(madrug, key=lambda p: (p[0].hour, p[0].minute)) if madrug else None
    tm = round(tokens_out / 1e6)
    C = {
        "record": {"n": rn, "fecha": fecha(rd)},
        "domingo": sum(1 for p in prompts if p[0].weekday() == 6) or None,
        "finde": sum(1 for p in prompts if p[0].weekday() >= 5),
        "largo": {"n": len(largo[2].split()), "fecha": fecha(largo[0])} if len(largo[2].split()) >= 150 else None,
        "interrupciones": interrupciones or None,
        "clears": clears if clears >= 5 else None,
        "tokensM": tm if tm >= 1 else None,
        "novelas": round(tokens_out * .75 / 80000),
        "tarde": {"hora": f"{tarde[0].hour}:{tarde[0].minute:02d}", "fecha": fecha(tarde[0])} if tarde and tarde[0].hour >= 1 else None,
    }
    D["curiosos"] = C

    # tarjetas: top 5 skills; si hay menos de 5, top 5 herramientas
    def tarjeta(nombre, usos):
        usos.sort(key=lambda x: x[0])
        c = len(set(u[1] for u in usos))
        return [nombre, len(usos), f"{usos[0][0].day} {MES3[usos[0][0].month - 1]}", len(set(u[0].date() for u in usos)), c]
    if len(skill_uso) >= 5:
        top = sorted(skill_uso.items(), key=lambda x: -len(x[1]))[:5]
        D["skills"] = [tarjeta("/" + (alias_skill.buscar(n, "/" + n) or n).lstrip("/"), u) for n, u in top]
        D["nSkills"], D["cartaNombre"], D["cartaPlural"] = len(skill_uso), "skill", "skills"
    else:
        top = sorted(tool_uso.items(), key=lambda x: -len(x[1]))[:5]
        D["skills"] = [tarjeta(n, u) for n, u in top]
        D["nSkills"], D["cartaNombre"], D["cartaPlural"] = len(tool_uso), "herramienta", "herramientas"
    c0 = D["skills"][0][4]
    D["cartaFrase"] = f"Está en 1 de cada {max(1, round(len(convs) / max(1, c0)))} conversaciones."

    # premios
    low = [p[2].lower() for p in prompts]
    cuenta = lambda pat: sum(1 for t in low if re.search(pat, t))
    gracias = cuenta(r"\bgracias\b")
    correc = cuenta(r"^\s*no[ ,.]|está mal|esta mal|no era|no es eso|te equivocaste|eso no")
    porque = cuenta(r"por qu[eé]")
    temas = {
        "video": (cuenta(r"video|reel|tiktok"), "clap", "Director de cine", "mensajes sobre videos y reels"),
        "codigo": (cuenta(r"\bbug|error|deploy|funci[oó]n|c[oó]digo|commit"), "key", "Programador del año", "mensajes sobre código y errores"),
        "ventas": (cuenta(r"cliente|venta|propuesta|cotizaci"), "plane", "Vendedor estrella", "mensajes sobre clientes y ventas"),
        "texto": (cuenta(r"escrib|redacta|correo|post\b|art[ií]culo"), "book", "Pluma de oro", "mensajes para escribir textos"),
    }
    P = []
    r_noche = noche / total
    if r_noche >= .10:
        P.append((r_noche * 10, ["moon", "Búho del año", f"1 de cada {round(1 / r_noche)} mensajes los mandaste después de medianoche."]))
    r_man = sum(h24.get(h, 0) for h in range(5, 9)) / total
    if r_man >= .12:
        P.append((r_man * 10, ["bulb", "Madrugador del año", f"{sum(h24.get(h, 0) for h in range(5, 9))} mensajes antes de las 9 de la mañana."]))
    if subagentes >= 30:
        P.append((min(3, subagentes / 200), ["orq", "Director de orquesta", f"Mandaste {subagentes:,} agentes a trabajar por ti.".replace(",", ".")]))
    if correc >= 20 and correc >= 3 * max(1, gracias):
        P.append((min(2.5, correc / max(1, gracias) / 4), ["stamp", "Jefe exigente", f"Lo corregiste {correc} veces. Le diste las gracias {gracias}."]))
    if gracias >= 20 and gracias / total >= .04:
        P.append((gracias / total * 30, ["heart", "Educación de otra época", f"Le diste las gracias {gracias} veces."]))
    if larga >= 4 * 3600:
        P.append((larga / 3600 / 5, ["key", "Maratonista", f"Tu conversación más larga duró {round(larga / 3600, 1)} horas.".replace(".", ",", 1)]))
    if best >= 14:
        P.append((best / 25, ["star", "Imparable", f"{best} días seguidos sin soltarlo."]))
    if len(con) >= 6:
        P.append((len(con) / 10, ["plane", "Explorador", f"Conectaste {len(con)} herramientas distintas."]))
    if len(skill_uso) >= 10:
        P.append((len(skill_uso) / 30, ["book", "Coleccionista de skills", f"Usaste {len(skill_uso)} skills distintas."]))
    if porque >= 25:
        P.append((porque / total * 40, ["bulb", "El curioso", f"Preguntaste “¿por qué?” {porque} veces."]))
    tk, (tn, tobj, ttit, ttxt) = max(temas.items(), key=lambda x: x[1][0])
    if tn >= 40:
        P.append((tn / total * 12, [tobj, ttit, f"{tn:,} {ttxt}.".replace(",", ".")]))
    P.append((.1, ["star", "Constante", f"Le hablaste {len(dias)} días este año."]))
    P.append((.05, ["heart", "Primera cita", f"Todo empezó el {fecha(p0[0])}."]))
    P.sort(key=lambda x: -x[0])
    colores = ["lilac", "lime", "salmon", "salmon", "lime"]
    D["premios"] = [p[1] + [colores[k]] for k, p in enumerate(P[:5])]
    D["_premiosPosibles"] = [p[1][1] for p in P]

    # perfil
    if subagentes >= 50:
        perfil = ("El orquestador", "La orquestadora")
    elif len(con) >= 8:
        perfil = ("El conector", "La conectora")
    elif len(skill_uso) >= 10:
        perfil = ("El arquitecto", "La arquitecta")
    elif r_noche >= .15:
        perfil = ("El búho", "La búho")
    elif best >= 21:
        perfil = ("El imparable", "La imparable")
    else:
        perfil = ("El constante", "La constante")
    D["_perfil"] = perfil

    # palabras para el mosaico
    wc = collections.Counter()
    for t in low:
        for w in re.findall(r"[a-záéíóúñ]{4,}", t):
            if w not in STOP:
                wc[w] += 1
    D["palabrasMosaico"] = [w for w, _ in wc.most_common(40)]
    return D


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--anio", type=int, default=datetime.date.today().year)
    ap.add_argument("--plantilla", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "plantilla.html"))
    ap.add_argument("--salida", default=os.path.expanduser("~/claude-wrapped/mi-wrapped.html"))
    ap.add_argument("--firma", default="", help="tu @ de Instagram o tu nombre, sale en la tarjeta final")
    ap.add_argument("--genero", choices=["m", "f"], default="m")
    ap.add_argument("--nombre", action="append", default=[], help='renombrar: "carpeta=Nombre" (proyectos, conectores o skills)')
    a = ap.parse_args()
    pares = dict(x.split("=", 1) for x in a.nombre if "=" in x)
    alias = Alias(pares)
    D = medir(a.anio, alias, alias, alias)
    D["perfil"] = D.pop("_perfil")[1 if a.genero == "f" else 0]
    D["firma"] = a.firma or "Claude Wrapped"
    posibles = D.pop("_premiosPosibles")
    os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
    json.dump(D, open(os.path.join(os.path.dirname(os.path.abspath(a.salida)), "datos.json"), "w"), ensure_ascii=False, indent=1)

    print(f"Mensajes {D['mensajes']:,} · conversaciones {D['conversaciones']:,} · minutos {D['minutos']:,} · días activos {D['diasActivos']}")
    print("Proyectos:", ", ".join(f"{n} ({v})" for n, v in D["proyectos"]))
    print("Conectores:", ", ".join(f"{n} ({v})" for n, v, _ in D["conectores"]) or "ninguno")
    print(f"Tarjetas de {D['cartaPlural']}:", ", ".join(f"{s[0]} ({s[1]})" for s in D["skills"]))
    ganados = [p[1] for p in D["premios"]]
    print("Premios:", ", ".join(ganados), "| otros posibles:", ", ".join(x for x in posibles if x not in ganados) or "ninguno")
    sin_uso = [k for k in pares if k not in alias.usados]
    if sin_uso:
        print("OJO, estos --nombre no calzaron con nada y no se aplicaron:", ", ".join(sin_uso))
    print("Perfil:", D["perfil"], "| hora favorita:", D["horaFav"], D["diaFav"])

    if a.plantilla:
        t = open(a.plantilla, encoding="utf-8").read()
        i, j = t.index("/*DATOS*/") + len("/*DATOS*/"), t.index("/*FIN_DATOS*/")
        publico = {k: v for k, v in D.items() if k != "conectoresOrigen"}  # identificadores internos: solo en datos.json
        t = t[:i] + json.dumps(publico, ensure_ascii=False) + t[j:]
        open(a.salida, "w", encoding="utf-8").write(t)
        print("Página lista:", os.path.abspath(a.salida))


if __name__ == "__main__":
    main()
