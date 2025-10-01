# cogs/economia.py
import sqlite3
import discord
from discord.ext import commands
from discord.ui import View, button

DB = "database.db"

# IDs dos cargos que podem adicionar/remover Yens
STAFF_ROLES = [
    1026195674078920857,
    1418682712591695994,
    1418682726466453535,
    1418682711798710414
]

def formatar_yens(valor: int) -> str:
    """Formata valores de Yens no padrão 1.000.000"""
    return f"{valor:,}".replace(",", ".")

class ConfirmacaoView(View):
    def __init__(self, ctx, user, valor, operacao):
        super().__init__(timeout=30)
        self.ctx = ctx
        self.user = user
        self.valor = valor
        self.operacao = operacao
        self.confirmado = None

    @button(label="✅ Confirmar", style=discord.ButtonStyle.success)
    async def confirmar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.ctx.author.id:
            return await interaction.response.send_message("Você não pode confirmar esta transação.", ephemeral=True)
        self.confirmado = True
        await interaction.response.edit_message(
            content=f"✅ Transação confirmada: {self.operacao} {formatar_yens(self.valor)} Yens para {self.user.mention}",
            view=None
        )
        self.stop()

    @button(label="❌ Cancelar", style=discord.ButtonStyle.danger)
    async def cancelar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.ctx.author.id:
            return await interaction.response.send_message("Você não pode cancelar esta transação.", ephemeral=True)
        self.confirmado = False
        await interaction.response.edit_message(content="❌ Transação cancelada.", view=None)
        self.stop()

class Economia(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.conn = sqlite3.connect(DB)
        self.c = self.conn.cursor()
        self._criar_tabelas()

    def cog_unload(self):
        self.conn.close()

    def _criar_tabelas(self):
        self.c.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            user_id INTEGER PRIMARY KEY,
            yens INTEGER DEFAULT 0
        )
        """)
        self.conn.commit()

    def tem_permissao(self, member: discord.Member):
        return any(role.id in STAFF_ROLES for role in member.roles)

    async def garantir_usuario(self, user_id):
        self.c.execute("INSERT OR IGNORE INTO usuarios (user_id) VALUES (?)", (user_id,))
        self.conn.commit()

    @commands.command(name="adddinheiro")
    async def adddinheiro(self, ctx, user: discord.Member, valor: int):
        if not self.tem_permissao(ctx.author):
            return await ctx.send("❌ Você não tem permissão para adicionar dinheiro.")
        await self.garantir_usuario(user.id)
        view = ConfirmacaoView(ctx, user, valor, "Adicionar")
        await ctx.send(f"💰 Deseja **adicionar {formatar_yens(valor)} Yens** para {user.mention}?", view=view)
        await view.wait()
        if view.confirmado:
            self.c.execute("UPDATE usuarios SET yens = yens + ? WHERE user_id = ?", (valor, user.id))
            self.conn.commit()

    @commands.command(name="retirardinheiro")
    async def retirardinheiro(self, ctx, user: discord.Member, valor: int):
        if not self.tem_permissao(ctx.author):
            return await ctx.send("❌ Você não tem permissão para retirar dinheiro.")
        await self.garantir_usuario(user.id)
        view = ConfirmacaoView(ctx, user, valor, "Remover")
        await ctx.send(f"💰 Deseja **remover {formatar_yens(valor)} Yens** de {user.mention}?", view=view)
        await view.wait()
        if view.confirmado:
            self.c.execute("UPDATE usuarios SET yens = yens - ? WHERE user_id = ?", (valor, user.id))
            self.conn.commit()

    @commands.command(name="transferir")
    async def transferir(self, ctx, alvo: discord.Member, valor: int):
        if valor <= 0:
            return await ctx.send("❌ Valor inválido.")
        await self.garantir_usuario(ctx.author.id)
        await self.garantir_usuario(alvo.id)
        self.c.execute("SELECT yens FROM usuarios WHERE user_id = ?", (ctx.author.id,))
        saldo = self.c.fetchone()[0]
        if saldo < valor:
            return await ctx.send(f"❌ Saldo insuficiente. Você tem {formatar_yens(saldo)} Yens.")
        view = ConfirmacaoView(ctx, alvo, valor, "Transferir")
        await ctx.send(f"💰 Deseja **transferir {formatar_yens(valor)} Yens** para {alvo.mention}?", view=view)
        await view.wait()
        if view.confirmado:
            self.c.execute("UPDATE usuarios SET yens = yens - ? WHERE user_id = ?", (valor, ctx.author.id))
            self.c.execute("UPDATE usuarios SET yens = yens + ? WHERE user_id = ?", (valor, alvo.id))
            self.conn.commit()

async def setup(bot):
    await bot.add_cog(Economia(bot))
