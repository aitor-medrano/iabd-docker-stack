"""Genera product_catalog.json (NDJSON) para MongoDB a partir de retail_db.

Cada documento es un producto de retail_db con su categoría y su departamento
anidados, unos atributos que solo tienen algunos productos (marca, público) y,
si alguien lo ha comprado, un array de reseñas. Las reseñas son SINTÉTICAS:
el cliente y la fecha salen de pedidos reales (COMPLETE o CLOSED) del producto,
pero la puntuación y el comentario se generan con una semilla fija, de modo que
el fichero es siempre el mismo.

Uso (dentro del nodo lab, que ya tiene SQLAlchemy y PyMySQL):
    python /sample-data/mongo/generar_catalogo.py --salida /workspace/product_catalog.json

Por defecto lee de mysql-retail con las variables MYSQL_* del contenedor.
Con --url se puede usar cualquier URL de SQLAlchemy (p. ej. sqlite:///retail.db).
"""
import argparse
import datetime as dt
import json
import os
import random
import re
from collections import defaultdict

from sqlalchemy import create_engine, text

SEMILLA = 2027
MAX_RESENAS = 4

# Marcas de varias palabras primero: se busca el prefijo más largo.
MARCAS = sorted(
    [
        "Under Armour", "Glove It", "Top Flite", "Team Golf", "Fitness Gear",
        "Quik Shade", "Elevation Training", "Teeter Hang", "Bag Boy",
        "Wild Sports", "Cleveland Golf", "TRUE linkswear", "Field & Stream",
        "E-Z Up", "Black Clover", "Old Town", "Boccieri Golf", "Tour Edge",
        "Nike", "adidas", "Reebok", "Majestic", "Diamondback", "LIJA",
        "Brooks", "Fitbit", "Garmin", "Merrell", "Bridgestone", "Quest",
        "Schutt", "Kijaro", "Titleist", "PUMA", "ASICS", "GoPro", "DBX",
        "Lotto", "Ogio", "Jordan", "McDavid", "YETI", "Bushnell", "PING",
        "Pelican", "Riddell", "SKLZ", "Coleman", "Callaway", "Columbia",
        "TaylorMade", "Clicgear", "Hirzl", "geckobrands",
    ],
    key=len,
    reverse=True,
)

PUBLICO = {
    "Men's": "men", "Women's": "women", "Kids'": "kids", "Youth": "youth",
    "Boys'": "boys", "Girls'": "girls", "Adult": "adult",
}

COMENTARIOS = {
    1: ["No lo recomiendo.", "Llegó defectuoso.", "Muy mala calidad."],
    2: ["Esperaba más por el precio.", "Talla más pequeña de lo normal."],
    3: ["Cumple, sin más.", "Correcto para empezar."],
    4: ["Buena relación calidad-precio.", "Muy cómodo, lo volvería a comprar."],
    5: ["¡Excelente!", "Perfecto para entrenar.", "El mejor que he tenido."],
}

CONSULTA_PRODUCTOS = text("""
    SELECT p.product_id, p.product_name, p.product_price, p.product_image,
           c.category_id, c.category_name, d.department_id, d.department_name
    FROM products p
    LEFT JOIN categories  c ON c.category_id   = p.product_category_id
    LEFT JOIN departments d ON d.department_id = c.category_department_id
    ORDER BY p.product_id
""")

CONSULTA_COMPRAS = text("""
    SELECT oi.order_item_product_id AS product_id,
           o.order_customer_id      AS customer_id,
           o.order_date             AS order_date
    FROM order_items oi
    JOIN orders o ON o.order_id = oi.order_item_order_id
    WHERE o.order_status IN ('COMPLETE', 'CLOSED')
    ORDER BY oi.order_item_id
""")


def url_por_defecto():
    return "mysql+pymysql://{u}:{p}@{h}:3306/{db}".format(
        u=os.getenv("MYSQL_USER", "iabd"),
        p=os.getenv("MYSQL_PASSWORD", "iabd"),
        h=os.getenv("MYSQL_HOST", "mysql-retail"),
        db=os.getenv("MYSQL_DATABASE_SOURCE", "retail_db"),
    )


def a_fecha(valor):
    """order_date llega como datetime (MySQL) o como texto (otras fuentes)."""
    if isinstance(valor, dt.datetime):
        return valor
    return dt.datetime.fromisoformat(str(valor)[:19])


def atributos(nombre):
    attrs = {}
    for marca in MARCAS:
        if nombre.startswith(marca + " ") or nombre.startswith(marca + "+"):
            attrs["brand"] = marca
            resto = nombre[len(marca):].strip()
            break
    else:
        resto = nombre
    for palabra, publico in PUBLICO.items():
        if re.match(re.escape(palabra) + r"(\s|$)", resto):
            attrs["audience"] = publico
            break
    return attrs


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default=url_por_defecto(), help="URL de SQLAlchemy")
    ap.add_argument("--salida", default="product_catalog.json")
    args = ap.parse_args()

    motor = create_engine(args.url)
    with motor.connect() as con:
        productos = con.execute(CONSULTA_PRODUCTOS).mappings().all()
        compras = con.execute(CONSULTA_COMPRAS).mappings().all()

    compradores = defaultdict(dict)  # product_id -> {customer_id: primera compra}
    for c in compras:
        fecha = a_fecha(c["order_date"])
        previa = compradores[c["product_id"]].get(c["customer_id"])
        if previa is None or fecha < previa:
            compradores[c["product_id"]][c["customer_id"]] = fecha

    rnd = random.Random(SEMILLA)
    n_resenas = 0
    with open(args.salida, "w", encoding="utf-8") as f:
        for p in productos:
            doc = {
                "_id": int(p["product_id"]),
                "name": p["product_name"],
                "price": round(float(p["product_price"]), 2),
            }
            # retail_db tiene huérfanos: 24 productos apuntan a categorías que no
            # existen y 10 categorías a un departamento 8 que no existe. Se
            # conservan sin el subdocumento que falta (útil para los tests de dbt).
            if p["category_id"] is not None:
                doc["category"] = {"id": int(p["category_id"]), "name": p["category_name"]}
                if p["department_id"] is not None:
                    doc["category"]["department"] = {
                        "id": int(p["department_id"]),
                        "name": p["department_name"],
                    }
            if p["product_image"]:
                doc["image_url"] = p["product_image"]
            attrs = atributos(p["product_name"])
            if attrs:
                doc["attributes"] = attrs

            clientes = sorted(compradores.get(p["product_id"], {}).items())
            if clientes:
                k = min(len(clientes), rnd.randint(1, MAX_RESENAS))
                resenas = []
                for customer_id, fecha in rnd.sample(clientes, k):
                    nota = rnd.choices([1, 2, 3, 4, 5], weights=[1, 1, 2, 4, 4])[0]
                    cuando = fecha + dt.timedelta(days=rnd.randint(3, 30))
                    resenas.append({
                        "customer_id": int(customer_id),
                        "rating": nota,
                        "comment": rnd.choice(COMENTARIOS[nota]),
                        "date": {"$date": cuando.strftime("%Y-%m-%dT%H:%M:%SZ")},
                    })
                resenas.sort(key=lambda r: r["date"]["$date"])
                doc["reviews"] = resenas
                n_resenas += len(resenas)

            f.write(json.dumps(doc, ensure_ascii=False) + "\n")

    print(f"{len(productos)} productos y {n_resenas} reseñas en {args.salida}")


if __name__ == "__main__":
    main()
