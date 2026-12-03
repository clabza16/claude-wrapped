# claude-wrapped

Tu año con Claude, en historias como el resumen anual de las apps de música: minutos, conversaciones,
tus proyectos en cuenta regresiva, ranking de conectores, tu hora favorita, datos curiosos, tus skills
como tarjetas coleccionables y premios. Con **tus datos reales**, medidos en tu computador.

![Claude Wrapped](preview.png)

Es una skill para **Claude Code**. El diseño es el mismo para todos; solo cambian los números.
La hice para mí ([@calbornoz.ia](https://www.instagram.com/calbornoz.ia/)) y la dejé lista para que
hagas el tuyo.

## Qué necesitas

- **Claude Code**: la pestaña Code de la app de escritorio de Claude, o Claude en la terminal.
- Python 3 (viene en Mac; en Windows, `winget install Python.Python.3.12`).
- Haber usado Claude Code en ese computador: la skill lee tu historial de `~/.claude`.

## Instalación (la forma fácil)

Pégale esto a Claude Code:

> Instala la skill de https://github.com/clabza16/claude-wrapped en ~/.claude/skills/claude-wrapped
> (copia la carpeta claude-wrapped del repositorio). Lee SKILL.md y claude_wrapped.py antes de
> instalarla y dime en una línea qué hacen.

Después abre una sesión nueva y escribe:

> /claude-wrapped

## Instalación a mano

```bash
git clone https://github.com/clabza16/claude-wrapped /tmp/claude-wrapped
mkdir -p ~/.claude/skills
cp -R /tmp/claude-wrapped/claude-wrapped ~/.claude/skills/
```

## Qué pasa al correrla

1. Claude te pregunta tu firma (tu @ o tu nombre) y si te dice "el" o "la".
2. Mide tu historial y te muestra un resumen: proyectos, conectores, skills, premios y perfil.
3. Si algo sale con nombre técnico (una carpeta, un conector), te propone uno mejor.
4. Publica tu página como artefacto privado de Claude, o la abre en tu navegador.
5. Avanzas tocando a la derecha y vuelves tocando a la izquierda.

## Qué mide

| Pantalla | Dato |
|---|---|
| Minutos y conversaciones | Tiempo activo dentro de cada conversación (pausas de menos de 10 min) |
| Mensajes y cuenta regresiva | Tus mensajes; top 5 proyectos (agrupa por repositorio) |
| Conectores | Top 5 por uso. Si usaste menos de 2, la sección no aparece |
| Hora favorita | Hora y día con más mensajes; mensajes entre 0 y 5 AM |
| Datos curiosos | Día récord, domingos, mensaje más largo, interrupciones, /clear, tokens escritos por Claude, tu mensaje más tarde. Cada uno aparece solo si hay dato |
| Tarjetas | Top 5 skills. Si usaste menos de 5, salen tus 5 herramientas más usadas |
| Premios | Hasta 5, con reglas fijas (búho del año, director de orquesta, maratonista, imparable…) |

## Privacidad

- `claude_wrapped.py` no usa internet: solo lee `~/.claude` y escribe tu página y un `datos.json`
  en `~/claude-wrapped/`.
- Tu página queda privada hasta que tú decidas compartirla. Antes de compartirla, revísala: muestra tu
  primer mensaje del año, los nombres de tus proyectos y las palabras que más usas.
- Al abrirse, la página carga sus fuentes y la librería 3D desde internet (Google Fonts y unpkg).

## Lo que no mide

- Tus chats de claude.ai ni los del celular: no quedan guardados en tu computador.
- Las horas y herramientas de conversaciones que Claude Code ya borró; de esas queda solo el texto
  de tus mensajes.
- Subirla a claude.ai (Configuración → Skills) no sirve: ahí corre en la nube y no ve tu historial.

## Licencia

MIT. Úsala, cámbiala, compártela.
