import sqlite3
import discord
from discord.ext import commands
from discord.ui import View, Button
import unicodedata
import re
import logging
import traceback
import os

DB = "database.db"
LOGFILE = "loja_debug.log"

logger = logging.getLogger("loja")
logger.setLevel(logging.DEBUG)
if not logger.handlers:
    fh = logging.FileHandler(LOGFILE, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fmt = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    fh.setFormatter(fmt)
    logger.addHandler(fh)

ICONS = {
    "Uniformes": "👕",
    "Armas": "⚔️",
    "Consumiveis": "🍖",
    "Equipamentos": "🛠️"
}

COLORS = {
    "Uniformes": 0x1abc9c,
    "Armas": 0xe74c3c,
    "Consumiveis": 0xf1c40f,
    "Equipamentos": 0x9b59b6
}

def normalizar(texto: str) -> str:
    """Remove acentos e deixa lowercase para comparação robusta."""
    if texto is None:
        return ""
    nf = unicodedata.normalize("NFD", texto)
    return "".join(c for c in nf if unicodedata.category(c) != "Mn").casefold()

def short_tb(tb: str, max_chars: int = 1500) -> str:
    """Encurta traceback para caber na mensagem do Discord."""
    return tb if len(tb) <= max_chars else tb[:max_chars-200] + "\n\n...[trace truncated]..."

class Loja(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.conn = sqlite3.connect(DB, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.c = self.conn.cursor()
        try:
            self.c.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                user_id INTEGER PRIMARY KEY,
                yens INTEGER DEFAULT 0
            )
            """)
            self.c.execute("""
            CREATE TABLE IF NOT EXISTS inventario (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                item_name TEXT,
                quantidade INTEGER DEFAULT 1,
                categoria TEXT
            )
            """)
            self.conn.commit()
        except Exception:
            logger.exception("Erro ao garantir tabelas iniciais")

    def garantir_usuario_db(self, user_id: int):
        try:
            self.c.execute("INSERT OR IGNORE INTO usuarios (user_id, yens) VALUES (?, 0)", (user_id,))
            self.conn.commit()
        except Exception:
            logger.exception("Erro em garantir_usuario_db")

    def pegar_yens(self, user_id: int) -> int:
        try:
            self.garantir_usuario_db(user_id)
            self.c.execute("SELECT yens FROM usuarios WHERE user_id = ?", (user_id,))
            row = self.c.fetchone()
            return int(row["yens"]) if row else 0
        except Exception:
            logger.exception("Erro em pegar_yens")
            return 0

    def set_yens(self, user_id: int, novo: int):
        try:
            self.garantir_usuario_db(user_id)
            self.c.execute("UPDATE usuarios SET yens = ? WHERE user_id = ?", (novo, user_id))
            self.conn.commit()
        except Exception:
            logger.exception("Erro em set_yens")

    async def adicionar_item_local(self, user_id: int, item_name: str, categoria: str, quantidade: int = 1):
        try:
            self.c.execute(
                "SELECT quantidade FROM inventario WHERE user_id = ? AND item_name = ? AND categoria = ?",
                (user_id, item_name, categoria)
            )
            r = self.c.fetchone()
            if r:
                nova = r["quantidade"] + quantidade
                self.c.execute(
                    "UPDATE inventario SET quantidade = ? WHERE user_id = ? AND item_name = ? AND categoria = ?",
                    (nova, user_id, item_name, categoria)
                )
            else:
                self.c.execute(
                    "INSERT INTO inventario (user_id, item_name, quantidade, categoria) VALUES (?, ?, ?, ?)",
                    (user_id, item_name, quantidade, categoria)
                )
            self.conn.commit()
        except Exception:
            logger.exception("Erro em adicionar_item_local")

    @commands.command(name="loja")
    async def mostrar_loja(self, ctx):
        try:
            self.c.execute("SELECT DISTINCT categoria FROM loja")
            categorias = [row["categoria"] for row in self.c.fetchall()]
            if not categorias:
                return await ctx.send("❌ Loja vazia.")

            paginas = []
            for categoria in categorias:
                self.c.execute(
                    "SELECT subcategoria, nome, preco FROM loja WHERE categoria = ? ORDER BY subcategoria, nome",
                    (categoria,)
                )
                itens = self.c.fetchall()
                embed = discord.Embed(
                    title=f"{ICONS.get(categoria,'🛒')} {categoria}",
                    description=f"💠 **Loja Oficial - Sombras e Glicínias**",
                    color=COLORS.get(categoria, 0x00FF00)
                )
                subcats = {}
                for row in itens:
                    sub = row["subcategoria"] or "Geral"
                    subcats.setdefault(sub, []).append((row["nome"], row["preco"]))
                for sub, lista in subcats.items():
                    linhas = [f"`{nome}` — ¥{preco:,}" for nome, preco in lista]
                    embed.add_field(name=sub, value="\n".join(linhas), inline=False)
                paginas.append(embed)

            class LojaView(View):
                def __init__(self, paginas):
                    super().__init__(timeout=180)
                    self.paginas = paginas
                    self.index = 0
                    self.message = None

                async def update_embed(self, interaction=None):
                    embed = self.paginas[self.index]
                    embed.set_footer(text=f"Página {self.index+1} de {len(self.paginas)} • Sombras e Glicínias")
                    if interaction:
                        await interaction.response.edit_message(embed=embed, view=self)
                    elif self.message:
                        await self.message.edit(embed=embed, view=self)

                @discord.ui.button(label="◀️", style=discord.ButtonStyle.gray)
                async def anterior(self, interaction, button):
                    self.index = (self.index - 1) % len(self.paginas)
                    await self.update_embed(interaction)

                @discord.ui.button(label="▶️", style=discord.ButtonStyle.gray)
                async def proximo(self, interaction, button):
                    self.index = (self.index + 1) % len(self.paginas)
                    await self.update_embed(interaction)

            view = LojaView(paginas)
            msg = await ctx.send(embed=paginas[0], view=view)
            view.message = msg

        except Exception:
            tb = traceback.format_exc()
            logger.error("Erro ao abrir a loja:\n" + tb)
            await ctx.send(f"❌ Erro ao abrir a loja.\nVer logs em `{os.path.abspath(LOGFILE)}`")

    @commands.command(name="comprar")
    async def comprar_item(self, ctx, *, itens_str: str):
        try:
            user_id = ctx.author.id
            self.garantir_usuario_db(user_id)
            yens = self.pegar_yens(user_id)

            pedidos = [p.strip() for p in re.split(r'\s*,\s*', itens_str) if p.strip()]
            respostas = []

            self.c.execute("SELECT id, nome, preco, categoria FROM loja")
            todos = self.c.fetchall()

            for pedido in pedidos:
                m = re.match(r'^\s*(\d+)\s*[x×]?\s*(.+)$', pedido, flags=re.IGNORECASE)
                if m:
                    qtd = int(m.group(1))
                    nome_busca = m.group(2).strip()
                else:
                    qtd = 1
                    nome_busca = pedido

                nome_norm = normalizar(nome_busca)
                encontrado = next((row for row in todos if normalizar(row["nome"]) == nome_norm), None)

                if not encontrado:
                    respostas.append(f"❌ {qtd}x **{nome_busca}** não encontrado.")
                    continue

                nome_real, preco, categoria = encontrado["nome"], int(encontrado["preco"]), encontrado["categoria"]
                custo = preco * qtd
                if yens >= custo:
                    yens -= custo
                    await self.adicionar_item_local(user_id, nome_real, categoria, quantidade=qtd)
                    respostas.append(f"✅ {qtd}x **{nome_real}** comprado(s) por ¥{custo:,}")
                else:
                    respostas.append(f"❌ Saldo insuficiente para {qtd}x **{nome_real}** (custa ¥{custo:,}).")

            self.set_yens(user_id, yens)
            desc = "\n".join(respostas) + f"\n\n💰 Saldo atual: **¥{yens:,}**"
            embed = discord.Embed(title="🛒 Compras", description=desc, color=0x00FF00)
            await ctx.send(embed=embed)

        except Exception:
            tb = traceback.format_exc()
            logger.exception("Erro em comprar_item:\n" + tb)
            await ctx.send(f"❌ Erro ao processar compra.\nVer logs em `{os.path.abspath(LOGFILE)}`")

    @commands.command(name="vender")
    async def vender_item(self, ctx, *, itens_str: str):
        try:
            user_id = ctx.author.id
            self.garantir_usuario_db(user_id)
            yens = self.pegar_yens(user_id)

            pedidos = [p.strip() for p in re.split(r'\s*,\s*', itens_str) if p.strip()]
            respostas = []

            self.c.execute("SELECT nome, preco, categoria FROM loja")
            todos = self.c.fetchall()

            for pedido in pedidos:
                m = re.match(r'^\s*(\d+)\s*[x×]?\s*(.+)$', pedido, flags=re.IGNORECASE)
                if m:
                    qtd = int(m.group(1))
                    nome_busca = m.group(2).strip()
                else:
                    qtd = 1
                    nome_busca = pedido

                nome_norm = normalizar(nome_busca)
                encontrado = next((row for row in todos if normalizar(row["nome"]) == nome_norm), None)

                if not encontrado:
                    respostas.append(f"❌ {qtd}x **{nome_busca}** não pode ser vendido (não encontrado na loja).")
                    continue

                nome_real, preco, categoria = encontrado["nome"], int(encontrado["preco"]), encontrado["categoria"]

                self.c.execute(
                    "SELECT quantidade FROM inventario WHERE user_id = ? AND item_name = ? AND categoria = ?",
                    (user_id, nome_real, categoria)
                )
                inv_row = self.c.fetchone()
                if not inv_row or inv_row["quantidade"] < qtd:
                    respostas.append(f"❌ Você não tem {qtd}x **{nome_real}** no inventário para vender.")
                    continue

                ganho = (preco // 2) * qtd
                yens += ganho

                nova_qtd = inv_row["quantidade"] - qtd
                if nova_qtd > 0:
                    self.c.execute(
                        "UPDATE inventario SET quantidade = ? WHERE user_id = ? AND item_name = ? AND categoria = ?",
                        (nova_qtd, user_id, nome_real, categoria)
                    )
                else:
                    self.c.execute(
                        "DELETE FROM inventario WHERE user_id = ? AND item_name = ? AND categoria = ?",
                        (user_id, nome_real, categoria)
                    )
                self.conn.commit()

                respostas.append(f"✅ {qtd}x **{nome_real}** vendido(s) por ¥{ganho:,}")

            self.set_yens(user_id, yens)
            desc = "\n".join(respostas) + f"\n\n💰 Saldo atual: **¥{yens:,}**"
            embed = discord.Embed(title="🛒 Vendas", description=desc, color=0xFFD700)
            await ctx.send(embed=embed)

        except Exception:
            tb = traceback.format_exc()
            logger.exception("Erro em vender_item:\n" + tb)
            await ctx.send(f"❌ Erro ao processar venda.\nVer logs em `{os.path.abspath(LOGFILE)}`")

async def setup(bot):
    await bot.add_cog(Loja(bot))
