"""Genera spark-defaults.conf a partir de la plantilla y del entorno.

    python3 render_conf.py <plantilla> <destino>

- Sustituye ${VAR} por el valor de la variable de entorno VAR.
- SPARK_EXTRA_JARS, si no viene en el entorno, se calcula con los .jar de
  EXTRA_JARS_DIR (por defecto /opt/spark/extra-jars), en orden alfabético.
- Si falta alguna variable, avisa y deja la línea comentada: una propiedad con
  un valor vacío o un ${...} literal daría errores más difíciles de entender.
"""
import glob
import os
import re
import sys

PATRON = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def main(plantilla, destino):
    entorno = dict(os.environ)
    if "SPARK_EXTRA_JARS" not in entorno:
        carpeta = entorno.get("EXTRA_JARS_DIR", "/opt/spark/extra-jars")
        entorno["SPARK_EXTRA_JARS"] = ",".join(sorted(glob.glob(os.path.join(carpeta, "*.jar"))))

    salida, faltan = [], set()
    for linea in open(plantilla, encoding="utf-8"):
        nombres = PATRON.findall(linea)
        sin_valor = [n for n in nombres if not entorno.get(n)]
        if linea.lstrip().startswith("#") or not nombres:
            salida.append(linea)
        elif sin_valor:
            faltan.update(sin_valor)
            salida.append("# (sin valor: " + ", ".join(sin_valor) + ") " + linea)
        else:
            salida.append(PATRON.sub(lambda m: entorno[m.group(1)], linea))

    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "w", encoding="utf-8") as f:
        f.writelines(salida)
    if faltan:
        print("render_conf: variables sin valor, propiedades omitidas: "
              + ", ".join(sorted(faltan)), file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
