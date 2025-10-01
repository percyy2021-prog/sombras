import sqlite3
import discord
from discord.ext import commands
import re

DB = "database.db"

ICONS = {
    "Uniformes": "◆",
    "Armas": "✦",
    "Consumiveis": "✧",
    "Equipamentos": "❖",
    "Vip": "♕"
}

STAFF_ROLES = {1026195674078920857, 1418682712591695994, 1418682726466453535, 1418682711798710414}

def is_staff(member: discord.Member) -> bool:
    return any(role.id in STAFF_ROLES for role in member.roles)

class Inventario(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.conn = sqlite3.connect(DB)
        self.c = self.conn.cursor()
        self._criar_tabelas()

    def _criar_tabelas(self):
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
        self.c.execute("""
        CREATE TABLE IF NOT EXISTS fichas (
            user_id INTEGER PRIMARY KEY,
            nome TEXT,
            imagem TEXT
        )
        """)
        self.conn.commit()

    async def garantir_usuario(self, user_id):
        self.c.execute("INSERT OR IGNORE INTO usuarios (user_id) VALUES (?)", (user_id,))
        self.conn.commit()

    async def adicionar_item(self, user_id, item_name, categoria, quantidade=1):
        self.c.execute(
            "SELECT quantidade FROM inventario WHERE user_id = ? AND item_name = ? AND categoria = ?",
            (user_id, item_name, categoria)
        )
        resultado = self.c.fetchone()
        if resultado:
            nova_qtd = resultado[0] + quantidade
            self.c.execute(
                "UPDATE inventario SET quantidade = ? WHERE user_id = ? AND item_name = ? AND categoria = ?",
                (nova_qtd, user_id, item_name, categoria)
            )
        else:
            self.c.execute(
                "INSERT INTO inventario (user_id, item_name, quantidade, categoria) VALUES (?, ?, ?, ?)",
                (user_id, item_name, quantidade, categoria)
            )
        self.conn.commit()

    async def remover_item(self, user_id, item_name, categoria, quantidade=1):
        self.c.execute(
            "SELECT quantidade FROM inventario WHERE user_id = ? AND item_name = ? AND categoria = ?",
            (user_id, item_name, categoria)
        )
        resultado = self.c.fetchone()
        if not resultado or resultado[0] < quantidade:
            print(f"[LOG] Falha remover_item: usuário {user_id} não possui {quantidade}x {item_name} (tem {resultado[0] if resultado else 0})")
            return False
        nova_qtd = resultado[0] - quantidade
        if nova_qtd > 0:
            self.c.execute(
                "UPDATE inventario SET quantidade = ? WHERE user_id = ? AND item_name = ? AND categoria = ?",
                (nova_qtd, user_id, item_name, categoria)
            )
        else:
            self.c.execute(
                "DELETE FROM inventario WHERE user_id = ? AND item_name = ? AND categoria = ?",
                (user_id, item_name, categoria)
            )
        self.conn.commit()
        return True

    @commands.command(name="inv")
    async def mostrar_inventario(self, ctx, usuario: discord.Member = None):
        if usuario is None:
            usuario = ctx.author

        await self.garantir_usuario(ctx.author.id)
        await self.garantir_usuario(usuario.id)

        self.c.execute("SELECT yens FROM usuarios WHERE user_id = ?", (usuario.id,))
        yens = self.c.fetchone()[0] or 0

        self.c.execute("SELECT nome, imagem FROM fichas WHERE user_id = ?", (usuario.id,))
        ficha = self.c.fetchone()
        if ficha:
            personagem_nome, personagem_img = ficha
        else:
            personagem_nome = usuario.display_name
            personagem_img = usuario.avatar.url

        self.c.execute(
            "SELECT categoria, item_name, quantidade FROM inventario WHERE user_id = ? ORDER BY categoria, item_name",
            (usuario.id,)
        )
        rows = self.c.fetchall()
        if not rows:
            if usuario == ctx.author:
                return await ctx.send("❌ Seu inventário está vazio!")
            else:
                return await ctx.send(f"❌ Inventário de {usuario.display_name} está vazio!")

        inventario = {}
        for cat, item, qtd in rows:
            inventario.setdefault(cat, []).append((item, qtd))

        embed = discord.Embed(
            title=f"Inventário de {personagem_nome}",
            description=f"💰 **Yens:** ¥{yens:,}\n━━━━━━━━━━━━━━━",
            color=0x2C2F33
        )
        embed.set_thumbnail(url=personagem_img)

        for cat, itens in inventario.items():
            valor = "\n".join([f"▫️ {item} — x{qtd}" for item, qtd in itens])
            embed.add_field(
                name=f"{ICONS.get(cat,'')} {cat}",
                value=valor,
                inline=False
            )

        embed.set_footer(text="Sombras & Glicínias — Sistema de Inventário")
        await ctx.send(embed=embed)

    @commands.command(name="additem")
    async def add_item(self, ctx, usuario: discord.Member, quantidade: int, categoria: str, *, item_name: str):
        """Adiciona qualquer item ao inventário de um usuário (apenas staff)."""
        if not is_staff(ctx.author):
            return await ctx.send("❌ Apenas a staff pode adicionar itens.")

        await self.garantir_usuario(usuario.id)

        categoria = categoria.title()
        if categoria not in ICONS:
            ICONS[categoria] = "❖"

        await self.adicionar_item(usuario.id, item_name, categoria, quantidade)
        await ctx.send(f"✅ Adicionado {quantidade}x **{item_name}** na categoria **{categoria}** para {usuario.display_name}.")

    @commands.command(name="retiraritem")
    async def retirar_item(self, ctx, usuario: discord.Member, quantidade: int, categoria: str, *, item_name: str):
        """Remove qualquer item do inventário de um usuário (apenas staff)."""
        if not is_staff(ctx.author):
            return await ctx.send("❌ Apenas a staff pode remover itens.")

        await self.garantir_usuario(usuario.id)

        categoria = categoria.title()
        sucesso = await self.remover_item(usuario.id, item_name, categoria, quantidade)
        if sucesso:
            await ctx.send(f"✅ Removido {quantidade}x **{item_name}** da categoria **{categoria}** de {usuario.display_name}.")
        else:
            await ctx.send(f"❌ Não foi possível remover {quantidade}x **{item_name}** de {usuario.display_name}. Verifique se ele possui o item.")

class ConfirmarView(discord.ui.View):
    def __init__(self, user):
        super().__init__(timeout=120)
        self.user = user
        self.value = None

    @discord.ui.button(label="✅ Confirmar", style=discord.ButtonStyle.green)
    async def confirmar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.user:
            return await interaction.response.send_message("❌ Apenas você pode confirmar.", ephemeral=True)
        self.value = True
        self.stop()
        await interaction.response.edit_message(content="✅ Troca confirmada!", embed=None, view=None)

    @discord.ui.button(label="❌ Cancelar", style=discord.ButtonStyle.red)
    async def cancelar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.user:
            return await interaction.response.send_message("❌ Apenas você pode cancelar.", ephemeral=True)
        self.value = False
        self.stop()
        await interaction.response.edit_message(content="♻️ Troca cancelada.", embed=None, view=None)


async def setup(bot):
    await bot.add_cog(Inventario(bot))
