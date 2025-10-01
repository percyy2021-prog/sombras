import sqlite3

DB = "database.db"
conn = sqlite3.connect(DB)
c = conn.cursor()

c.execute("SELECT DISTINCT categoria FROM loja")
categorias = [row[0] for row in c.fetchall()]
print("Categorias encontradas:", categorias)
print("Total de páginas (categorias):", len(categorias))

for cat in categorias:
    c.execute("SELECT COUNT(*) FROM loja WHERE categoria = ?", (cat,))
    total = c.fetchone()[0]
    print(f"Categoria: {cat} → {total} itens")

conn.close()
