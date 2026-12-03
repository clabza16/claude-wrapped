---
name: claude-wrapped
description: Arma el "Claude Wrapped" de la persona, su resumen del año con Claude al estilo del resumen anual de las apps de música, con SUS datos reales de Claude Code. Mide su historial local (mensajes, minutos, conversaciones, proyectos, conectores, skills, hora favorita, datos curiosos, premios) y lo pone en una página de historias interactiva con diseño fijo. Úsala cuando digan "hazme mi Claude Wrapped", "mi wrapped de Claude", "/claude-wrapped", "mi resumen del año con Claude", "cuánto usé Claude este año" o "mi año con Claude".
---

# Claude Wrapped

Arma la página de historias del año de la persona con Claude. **El diseño es fijo**: `plantilla.html`
(en esta misma carpeta) no se edita nunca. Solo cambian los datos, y los mide `claude_wrapped.py`
(también en esta carpeta) desde `~/.claude` en este computador. El script no usa internet.

## Pasos

1. **Pregunta en un solo mensaje** (con AskUserQuestion si está disponible):
   - Qué firma quiere en la tarjeta final: su @ de Instagram o su nombre.
   - Si le dices "el" o "la" (su perfil sale como "El orquestador" o "La orquestadora").

2. **Corre el script** desde la carpeta de esta skill:
   ```bash
   python3 "<carpeta de esta skill>/claude_wrapped.py" --salida ~/claude-wrapped/mi-wrapped.html --firma "<firma>" --genero <m|f>
   ```
   Si sale "Encontré muy pocos mensajes", dile que esta skill necesita su historial de Claude Code en este
   computador y detente.

3. **Muéstrale el resumen** que imprime el script: proyectos, conectores, tarjetas, premios y perfil.
   Si algo sale con un nombre poco claro (el nombre técnico de una carpeta, una skill con nombre largo,
   o un conector "Conector 1", "Conector 2"…), propón un nombre y pregúntale si le sirve. Para los
   conectores, `~/claude-wrapped/datos.json` trae en `conectoresOrigen` el identificador de cada uno y
   algunas de sus herramientas: úsalas para adivinar qué es (por ejemplo `crm_buscar` → su CRM).
   Después vuelve a correr el paso 2 agregando `--nombre "nombre-actual=Nombre nuevo"` por cada cambio.
   El nombre actual puede ser el que muestra el resumen ("Conector 1", "Mi proyecto", "/mi-skill-larga")
   o el técnico. Si el script imprime "OJO, estos --nombre no calzaron", corrige ese nombre y corre de nuevo.

4. **Publica** `~/claude-wrapped/mi-wrapped.html` tal cual:
   - Si tienes la herramienta de artefactos de Claude, publícalo como artefacto, con el ícono "sparkle".
     Queda privado: avísale que lo comparte desde el botón "Compartir" de la página.
   - Si no la tienes, ábrelo en su navegador (`open` en Mac, `xdg-open` en Linux, `start` en Windows).

5. **Cierra en pocas líneas:** el link o la ruta del archivo, cómo se usa (toca a la derecha para avanzar,
   a la izquierda para volver) y qué no se pudo medir.

## Reglas

- No edites `plantilla.html` ni el HTML que genera el script: ni textos, ni colores, ni pantallas.
  Si algo se ve mal, díselo a la persona en vez de arreglarlo a mano.
- No inventes ni redondees datos: todo lo que aparece sale del script. Puedes revisar
  `~/claude-wrapped/datos.json` para responder preguntas sobre los números.
- No subas ni compartas el archivo sin que la persona lo pida.

## Qué no se puede medir (díselo al cerrar)

- Sus chats de claude.ai y del celular: no quedan guardados en `~/.claude`.
- Las horas y las herramientas solo salen de las conversaciones que siguen guardadas en el computador.
  Claude Code borra las antiguas según su configuración; de esas solo queda el texto de los mensajes.
