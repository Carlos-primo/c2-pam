"""Resumen corto de la clase para la profesora, que el C2Pilot escribe al cerrar.

No llama al Claude: sale solo de lo que el programa contó en la clase (placar del día y acumulado,
correcciones, lo que la profesora enseñó). Sirve para preparar el próximo encuentro y para la
skill tarefas-pam, que arma la tarea de casa.
"""

import re
from collections import Counter

OTRO_IDIOMA = {"habló en portugués", "habló en inglés"}
CITA = re.compile(r"\(([^()]+?,\s*(?:clase|aula|lección|leccion|unidad)\s*\d+)\)", re.I)


def _clase_de(porque: str) -> str:
    m = CITA.search(porque or "")
    return m.group(1) if m else ""


def _partes(clave: str) -> tuple:
    errado, _, certo = clave.partition("→")
    return errado.strip(), certo.strip()


def montar(alumno: str, fecha: str, minutos: int, correcciones: list, placar_dia: dict, acumulado: dict,
           ensino: list, pide: str, n_correcciones=None) -> str:
    """fecha en dd/mm/aaaa; correcciones con "claves" y "porque"; placar_dia clave -> veces hoy;
    acumulado clave -> {"total", "aulas"}; ensino: lo que la profesora corrigió o explicó hoy."""
    clase_de_clave, clases = {}, Counter()
    for c in correcciones:
        clase = _clase_de(c.get("porque"))
        if not clase:
            continue
        clases[clase] += 1
        for k in c.get("claves", []):
            clase_de_clave.setdefault(k, clase)

    en_pt = sum(n for k, n in placar_dia.items() if k in OTRO_IDIOMA)
    errores = sorted(((k, n) for k, n in placar_dia.items() if k not in OTRO_IDIOMA and "→" in k),
                     key=lambda kv: (-kv[1], -acumulado.get(kv[0], {}).get("total", 0)))
    # Repetido: más de una vez hoy, o ya apareció en otra clase.
    repetidos = [(k, n) for k, n in errores if n >= 2 or len(acumulado.get(k, {}).get("aulas", {})) >= 2]
    resto = [k for k, n in errores if (k, n) not in repetidos]

    veces = "vez" if en_pt == 1 else "veces"
    n = len(correcciones) if n_correcciones is None else n_correcciones
    corr = "corrección" if n == 1 else "correcciones"
    lineas = [f"# Resumen de la clase de {alumno} · {fecha}", "",
              f"{minutos} {'minuto' if minutos == 1 else 'minutos'} con el C2Pilot · {n} {corr} · "
              f"habló en portugués {en_pt} {veces}", ""]
    if repetidos:
        lineas += ["## Errores que se repiten", "", "| Dijo | Lo correcto | Hoy | En total | Clases |",
                   "|---|---|---|---|---|"]
        for k, n in repetidos:
            a = acumulado.get(k, {})
            lineas.append(f"| {_partes(k)[0]} | {_partes(k)[1]} | {n} | {a.get('total', n)} | "
                          f"{len(a.get('aulas', {})) or 1} |")
        lineas.append("")
    if resto:
        lineas += ["## Otros errores de hoy", "",
                   " · ".join(f"{_partes(k)[0]} → {_partes(k)[1]}" for k in resto), ""]
    if ensino:
        lineas += ["## Lo que corregiste o explicaste", "", *[f"- {e}" for e in ensino], ""]
    if clases:
        lineas += ["## Temas del currículo para repasar", ""]
        lineas += [f"- {a} ({n} {'vez' if n == 1 else 'veces'})" for a, n in clases.most_common(6)]
        lineas.append("")
    lineas += ["## Siguiente paso", "", pide, ""]
    return "\n".join(lineas)
