import json, sqlite3

DB = "database.db"

conn = sqlite3.connect(DB)
c = conn.cursor()

c.execute("""
CREATE TABLE IF NOT EXISTS loja (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT,
    preco INTEGER,
    categoria TEXT,
    subcategoria TEXT,
    outros_dados TEXT
)
""")

with open("loja.json", "r", encoding="utf-8") as f:
    dados = json.load(f)

for categoria, itens in dados.items():

    if isinstance(itens, dict):
        for subcat, subitens in itens.items():
            for item in subitens:
                c.execute(
                    "INSERT INTO loja (nome, preco, categoria, subcategoria, outros_dados) VALUES (?, ?, ?, ?, ?)",
                    (item["nome"], item.get("preco", 0), categoria, subcat, json.dumps(item))
                )
    else:
        for item in itens:
            c.execute(
                "INSERT INTO loja (nome, preco, categoria, subcategoria, outros_dados) VALUES (?, ?, ?, ?, ?)",
                (item["nome"], item.get("preco", 0), categoria, None, json.dumps(item))
            )

conn.commit()
conn.close()
print("Loja populada!")
