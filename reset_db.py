import sqlite3

DB = "database.db"

conn = sqlite3.connect(DB)
c = conn.cursor()

c.execute("DROP TABLE IF EXISTS loja")

c.execute("""
CREATE TABLE loja (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT,
    preco INTEGER,
    categoria TEXT,
    subcategoria TEXT,
    outros_dados TEXT
)
""")

conn.commit()
conn.close()

print("✅ Banco de dados resetado e tabela 'loja' criada com sucesso!")
