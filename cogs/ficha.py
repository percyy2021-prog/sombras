# cogs/ficha.py
import sqlite3
import discord
from discord.ext import commands
from discord.ui import View, Button
import traceback
import re

# -------------------- CONSTANTES --------------------
DB = "database.db"
LOG_CHANNEL_ID = 123456789012345678  # <--- Troque pelo ID do canal de logs
MAX_NIVEL = 20
RPG_LOGO = "https://i.imgur.com/3srvkwT.png"

XP_TABLE = {
    1: 0, 2: 2, 3: 4, 4: 6, 5: 10,
    6: 16, 7: 23, 8: 31, 9: 40, 10: 50,
    11: 61, 12: 71, 13: 87, 14: 102, 15: 119,
    16: 139, 17: 162, 18: 188, 19: 218, 20: 253,
}

STAFF_ROLES = {
    1026195674078920857,
    1418682712591695994,
    1418682726466453535,
    1418682711798710414,
    1415428289954054234
}

# -------------------- FUNÇÕES UTILITÁRIAS --------------------
def is_staff(member: discord.Member) -> bool:
    return any(role.id in STAFF_ROLES for role in member.roles)

def barra_progresso(nivel_atual, max_nivel=4):
    nivel_atual = max(0, min(max_nivel, int(nivel_atual or 0)))
    return "■" * nivel_atual + "□" * (max_nivel - nivel_atual)

# -------------------- VIEWS --------------------
class ConfirmarView(View):
    def __init__(self, user: discord.Member, timeout: int = 120):
        super().__init__(timeout=timeout)
        self.user = user
        self.value = None

    @discord.ui.button(label="✅ Confirmar", style=discord.ButtonStyle.green)
    async def confirmar(self, interaction: discord.Interaction, button: Button):
        if interaction.user != self.user:
            return await interaction.response.send_message("❌ Apenas quem iniciou pode confirmar.", ephemeral=True)
        self.value = True
        self.stop()
        await interaction.response.edit_message(content="✅ Confirmado!", embed=None, view=None)

    @discord.ui.button(label="♻️ Refazer", style=discord.ButtonStyle.grey)
    async def refazer(self, interaction: discord.Interaction, button: Button):
        if interaction.user != self.user:
            return await interaction.response.send_message("❌ Apenas quem iniciou pode refazer.", ephemeral=True)
        self.value = False
        self.stop()
        await interaction.response.edit_message(content="♻️ Refazer selecionado.", embed=None, view=None)

class FichaPager(discord.ui.View):
    def __init__(self, bot, pages, autor_id):
        super().__init__(timeout=120)
        self.bot = bot
        self.pages = pages
        self.index = 0
        self.autor_id = autor_id
        self.message = None  # inicializa vazio

    def set_message(self, msg: discord.Message):
        """Define a mensagem associada à View."""
        self.message = msg

    async def update_page(self, interaction: discord.Interaction):
        """Atualiza o embed para a página atual."""
        await interaction.response.edit_message(embed=self.pages[self.index], view=self)

    @discord.ui.button(label="◀️", style=discord.ButtonStyle.gray)
    async def prev(self, interaction: discord.Interaction, button: Button):
        self.index = (self.index - 1) % len(self.pages)
        await self.update(interaction)

    @discord.ui.button(label="▶️", style=discord.ButtonStyle.gray)
    async def next(self, interaction: discord.Interaction, button: Button):
        self.index = (self.index + 1) % len(self.pages)
        await self.update(interaction)

# -------------------- COG --------------------
class FichaWizard(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.conn = sqlite3.connect(DB, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.c = self.conn.cursor()
        self._criar_tabelas()
        self._ensure_schema()

    # -------------------- DATABASE --------------------
    def _criar_tabelas(self):
        self.c.execute("""
        CREATE TABLE IF NOT EXISTS fichas (
            user_id INTEGER PRIMARY KEY,
            nome TEXT,
            imagem TEXT,
            raca TEXT,
            poder_tipo TEXT,
            poder_nome TEXT,
            forca INTEGER DEFAULT 0,
            destreza INTEGER DEFAULT 0,
            constituicao INTEGER DEFAULT 0,
            inteligencia INTEGER DEFAULT 0,
            sabedoria INTEGER DEFAULT 0,
            carisma INTEGER DEFAULT 0,
            xp INTEGER DEFAULT 0,
            nivel INTEGER DEFAULT 1
        )""")
        self.c.execute("""
        CREATE TABLE IF NOT EXISTS marcos_resp (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            marco TEXT,
            nivel INTEGER DEFAULT 0,
            UNIQUE(user_id, marco)
        )""")
        self.c.execute("""
        CREATE TABLE IF NOT EXISTS treinos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            categoria TEXT,
            nivel INTEGER DEFAULT 0,
            UNIQUE(user_id, categoria)
        )""")
        self.conn.commit()

    def _has_column(self, table: str, column: str) -> bool:
        try:
            self.c.execute(f"PRAGMA table_info({table})")
            cols = [r["name"] for r in self.c.fetchall()]
            return column in cols
        except Exception:
            return False

    def _ensure_schema(self):
        # garante colunas novas se DB antigo
        try:
            if not self._has_column("fichas", "xp"):
                self.c.execute("ALTER TABLE fichas ADD COLUMN xp INTEGER DEFAULT 0")
            if not self._has_column("fichas", "nivel"):
                self.c.execute("ALTER TABLE fichas ADD COLUMN nivel INTEGER DEFAULT 1")

            if not self._has_column("treinos", "categoria"):
                self.c.execute("ALTER TABLE treinos ADD COLUMN categoria TEXT")
            if not self._has_column("treinos", "nivel"):
                self.c.execute("ALTER TABLE treinos ADD COLUMN nivel INTEGER DEFAULT 0")

            if not self._has_column("marcos_resp", "marco"):
                self.c.execute("ALTER TABLE marcos_resp ADD COLUMN marco TEXT")
            if not self._has_column("marcos_resp", "nivel"):
                self.c.execute("ALTER TABLE marcos_resp ADD COLUMN nivel INTEGER DEFAULT 0")

            self.conn.commit()
        except Exception:
            tb = traceback.format_exc()
            try:
                log_ch = self.bot.get_channel(LOG_CHANNEL_ID)
                if log_ch:
                    self.bot.loop.create_task(log_ch.send(f"Erro ao garantir schema de DB:\n```\n{tb}\n```"))
            except Exception:
                pass

    def cog_unload(self):
        try:
            self.conn.close()
        except Exception:
            pass

    # -------------------- LOG DE ERRO --------------------
    async def _log_error(self, ctx_or_channel, tb: str):
        short_tb = tb if len(tb) <= 1500 else tb[:1400] + "\n\n...[trace truncated]"
        try:
            if hasattr(ctx_or_channel, "send"):
                await ctx_or_channel.send(embed=discord.Embed(
                    title="❌ Erro interno",
                    description=f"```py\n{short_tb}\n```",
                    color=0xE74C3C
                ))
        except Exception:
            pass
        try:
            log_ch = self.bot.get_channel(LOG_CHANNEL_ID)
            if log_ch:
                await log_ch.send(f"Traceback (ficha cog):\n```\n{tb}\n```")
        except Exception:
            pass

    # -------------------- NÍVEL / XP --------------------
    def _recalcular_nivel(self, user_id: int):
        self.c.execute("SELECT xp FROM fichas WHERE user_id=?", (user_id,))
        row = self.c.fetchone()
        if not row:
            return None
        xp = row["xp"] or 0
        nivel = 1
        for lvl, req in XP_TABLE.items():
            if xp >= req:
                nivel = lvl
        nivel = min(nivel, MAX_NIVEL)
        self.c.execute("UPDATE fichas SET nivel=? WHERE user_id=?", (nivel, user_id))
        self.conn.commit()
        return nivel

    # -------------------- PÁGINAS --------------------
    def _build_pages_for_user(self, ficha_row: sqlite3.Row):
        pages = []
        nome = ficha_row["nome"] or "Sem nome"
        imagem = ficha_row["imagem"] or None
        raca = ficha_row["raca"] or "—"
        poder_tipo = ficha_row["poder_tipo"] or "—"
        poder_nome = ficha_row["poder_nome"] or "—"
        xp = ficha_row["xp"] or 0
        nivel = ficha_row["nivel"] or 1
        user_id = ficha_row["user_id"]

        # Emoji do poder
        poder_emoji = "💨" if poder_tipo.lower() == "respiração" else "🩸"

        # Página 1 — Ficha principal
        embed1 = discord.Embed(title=f"📜 Ficha do {nome}", color=0x6B238E)
        if imagem:
            try: embed1.set_thumbnail(url=imagem)
            except: pass
        embed1.add_field(name="🧑 Informações", value=f"**Raça:** {raca}\n**Nível:** {nivel}\n**XP:** {xp}/{XP_TABLE.get(nivel+1,'—')}", inline=False)
        embed1.add_field(name=f"{poder_emoji} Poder", value=f"**Tipo:** {poder_tipo}\n**Nome:** {poder_nome}", inline=False)
        atributos = (
            f"**Força:** {ficha_row['forca']}\n"
            f"**Destreza:** {ficha_row['destreza']}\n"
            f"**Constituição:** {ficha_row['constituicao']}\n"
            f"**Inteligência:** {ficha_row['inteligencia']}\n"
            f"**Sabedoria:** {ficha_row['sabedoria']}\n"
            f"**Carisma:** {ficha_row['carisma']}"
        )
        embed1.add_field(name="💪 Atributos", value=atributos, inline=False)
        embed1.set_footer(text="Bot oficial Sombras & Glicínias", icon_url=RPG_LOGO)
        pages.append(embed1)

        # Página 2 — Marcos
        embed2 = discord.Embed(title="🌬️ Marcos da Respiração", color=0x1abc9c)
        if poder_tipo.lower() != "respiração":
            embed2.description = "Este personagem não possui poder do tipo Respiração."
        else:
            marcos_ord = ["Simples", "Médio", "Avançado", "Complexo", "Supremo"]
            lines = []
            for m in marcos_ord:
                self.c.execute("SELECT nivel FROM marcos_resp WHERE user_id=? AND marco=?", (user_id, m))
                r = self.c.fetchone()
                nivel_atual = int(r["nivel"]) if r else 0
                lines.append(f"{m}:   {barra_progresso(nivel_atual,4)}")
            embed2.description = "\n━━━━━━━━━━━━━━━\n" + "\n".join(lines) + "\n━━━━━━━━━━━━━━━"
        embed2.set_footer(text="Marcos — Sombras & Glicínias")
        pages.append(embed2)

        # Página 3 — Treinos
        categorias = ["Atributagem", "Agilidade", "Resistência", "Conhecimento", "Manejo de Arma"]
        lines = []
        for cat in categorias:
            self.c.execute("SELECT nivel FROM treinos WHERE user_id=? AND categoria=?", (user_id, cat))
            r = self.c.fetchone()
            nivel_atual = int(r["nivel"]) if r else 0
            lines.append(f"{cat}:   {barra_progresso(nivel_atual,4)}")
        embed3 = discord.Embed(
            title="⚔️ Treinamentos",
            description="\n━━━━━━━━━━━━━━━\n" + "\n".join(lines) + "\n━━━━━━━━━━━━━━━",
            color=0x8C1717
        )
        embed3.set_footer(text="Treinos — Sombras & Glicínias")
        pages.append(embed3)

        return pages

    # -------------------- WIZARD --------------------
    async def wizard_ficha(self, ctx, editar=False, respostas_antigas=None, usuario_alvo=None):
        try:
            if usuario_alvo is None: usuario_alvo = ctx.author

            perguntas = [
                ("nome","Qual é o nome do personagem?"),
                ("raca","Qual é a raça do personagem?"),
                ("imagem","Cole a URL da imagem (opcional, envie 'nenhuma' se não quiser):"),
                ("poder_tipo","Qual é o seu estilo de combate? (Respiração/Kekkijutsu)"),
                ("poder_nome","Qual é o nome da sua classe/poder?"),
                ("forca","Defina a Força (número):"),
                ("destreza","Defina a Destreza (número):"),
                ("constituicao","Defina a Constituição (número):"),
                ("inteligencia","Defina a Inteligência (número):"),
                ("sabedoria","Defina a Sabedoria (número):"),
                ("carisma","Defina o Carisma (número):")
            ]

            respostas = {}
            def check(m): return m.author == ctx.author and m.channel == ctx.channel

            for chave, pergunta in perguntas:
                default = f"(Atual: {respostas_antigas[chave]}) " if respostas_antigas and chave in respostas_antigas else ""
                prompt = await ctx.send(f"{default}{pergunta}")
                try:
                    resposta_msg = await self.bot.wait_for("message", check=check, timeout=180)
                except Exception:
                    await ctx.send("⏰ Tempo esgotado. Ficha cancelada.")
                    try: await prompt.delete()
                    except: pass
                    return None

                resposta = resposta_msg.content.strip()
                if chave == "imagem" and resposta.lower() == "nenhuma": resposta = ""
                if chave in ["forca","destreza","constituicao","inteligencia","sabedoria","carisma"]:
                    try: resposta = int(resposta)
                    except ValueError:
                        await ctx.send(f"❌ Você deve digitar um número para {chave}. Ficha cancelada.")
                        try: await prompt.delete(); await resposta_msg.delete()
                        except: pass
                        return None
                respostas[chave] = resposta
                try: await prompt.delete(); await resposta_msg.delete()
                except: pass

            nivel = respostas_antigas["nivel"] if respostas_antigas else 1
            xp = respostas_antigas["xp"] if respostas_antigas else 0

            # Embed preview
            embed = discord.Embed(title=f"📋 Preview da ficha de {usuario_alvo.display_name}", color=0x2ECC71)
            embed.add_field(name="✅ Confirme os dados antes de salvar.", value="Você poderá refazer se necessário.", inline=False)
            view = ConfirmarView(ctx.author)
            preview_msg = await ctx.send(f"Confirme a ficha de {usuario_alvo.display_name}:", embed=embed, view=view)
            await view.wait()

            if view.value is None:
                await ctx.send("⏰ Tempo esgotado. Ficha cancelada.")
                return None
            elif view.value is False:
                return await self.wizard_ficha(ctx, editar=editar, respostas_antigas=respostas_antigas, usuario_alvo=usuario_alvo)

            # Salva no DB
            self.c.execute("""
                INSERT OR REPLACE INTO fichas (
                    user_id, nome, imagem, raca, poder_tipo, poder_nome,
                    forca, destreza, constituicao, inteligencia, sabedoria, carisma,
                    xp, nivel
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                usuario_alvo.id,
                respostas.get("nome",""),
                respostas.get("imagem",""),
                respostas.get("raca",""),
                respostas.get("poder_tipo",""),
                respostas.get("poder_nome",""),
                respostas.get("forca",0),
                respostas.get("destreza",0),
                respostas.get("constituicao",0),
                respostas.get("inteligencia",0),
                respostas.get("sabedoria",0),
                respostas.get("carisma",0),
                xp, nivel
            ))
            self.conn.commit()
            await ctx.send(f"✅ Ficha de {usuario_alvo.display_name} salva com sucesso!")
            return respostas
        except Exception:
            tb = traceback.format_exc()
            await self._log_error(ctx, tb)

    # -------------------- COMANDOS --------------------
    @commands.command(name="ficha")
    async def ficha_cmd(self, ctx, alvo: discord.Member = None):
        try:
            if alvo is None: alvo = ctx.author
            self.c.execute("SELECT * FROM fichas WHERE user_id=?", (alvo.id,))
            row = self.c.fetchone()
            if not row: return await ctx.send(f"❌ Ficha de {alvo.display_name} não encontrada.")
            pages = self._build_pages_for_user(row)
            view = FichaPager(self.bot, pages, ctx.author.id)
            msg = await ctx.send(embed=pages[0], view=view)
            view.message = msg
        except Exception:
            tb = traceback.format_exc()
            await self._log_error(ctx, tb)

    # Comandos de criação/edição para staff
    @commands.command(name="novopj")
    async def criar_ficha_cmd(self, ctx, alvo: discord.Member = None):
        if not is_staff(ctx.author):
            return await ctx.send("❌ Apenas staff pode criar fichas para outros.")
        if alvo is None:
            return await ctx.send("❌ Mencione o usuário. Ex: `!novopj @usuario`")
        await self.wizard_ficha(ctx, usuario_alvo=alvo)

    @commands.command(name="editar")
    async def editar_ficha_cmd(self, ctx, alvo: discord.Member = None):
        if not is_staff(ctx.author):
            return await ctx.send("❌ Apenas staff pode editar fichas.")
        if alvo is None:
            return await ctx.send("❌ Mencione o usuário. Ex: `!editar @usuario`")
        self.c.execute("SELECT * FROM fichas WHERE user_id=?", (alvo.id,))
        row = self.c.fetchone()
        if not row:
            return await ctx.send(f"❌ Ficha de {alvo.display_name} não encontrada.")
        respostas_antigas = dict(row)
        await self.wizard_ficha(ctx, editar=True, respostas_antigas=respostas_antigas, usuario_alvo=alvo)
 # ---------------- comandos de STAFF para marcos/treinos ----------------
    @commands.command(name="add_marco")
    async def add_marco(self, ctx, alvo: discord.Member, *, marco: str):
        if not is_staff(ctx.author):
            return await ctx.send("❌ Apenas staff pode usar este comando.")
        marco_norm = marco.strip().capitalize()
        allowed = ["Simples", "Médio", "Avançado", "Complexo", "Supremo"]
        if marco_norm not in allowed:
            return await ctx.send(f"❌ Marco inválido. Use: {', '.join(allowed)}")
        self.c.execute("SELECT nivel FROM marcos_resp WHERE user_id=? AND marco=?", (alvo.id, marco_norm))
        r = self.c.fetchone()
        nivel_atual = int(r["nivel"]) if r else 0
        if nivel_atual >= 4:
            return await ctx.send("⚠️ Este marco já está no nível máximo.")
        if r:
            self.c.execute("UPDATE marcos_resp SET nivel=? WHERE user_id=? AND marco=?", (nivel_atual + 1, alvo.id, marco_norm))
        else:
            self.c.execute("INSERT INTO marcos_resp(user_id, marco, nivel) VALUES(?,?,?)", (alvo.id, marco_norm, 1))
        self.conn.commit()
        await ctx.send(f"✅ Marco **{marco_norm}** de {alvo.display_name} aumentado para {nivel_atual+1}/4.")

    @commands.command(name="remove_marco")
    async def remove_marco(self, ctx, alvo: discord.Member, *, marco: str):
        if not is_staff(ctx.author):
            return await ctx.send("❌ Apenas staff pode usar este comando.")
        marco_norm = marco.strip().capitalize()
        self.c.execute("SELECT nivel FROM marcos_resp WHERE user_id=? AND marco=?", (alvo.id, marco_norm))
        r = self.c.fetchone()
        if not r:
            return await ctx.send("⚠️ Marco não encontrado para este usuário.")
        nivel_atual = int(r["nivel"])
        novo = max(0, nivel_atual - 1)
        self.c.execute("UPDATE marcos_resp SET nivel=? WHERE user_id=? AND marco=?", (novo, alvo.id, marco_norm))
        self.conn.commit()
        await ctx.send(f"✅ Marco **{marco_norm}** de {alvo.display_name} reduzido para {novo}/4.")

    @commands.command(name="add_treino")
    async def add_treino(self, ctx, alvo: discord.Member, categoria: str, nivel: int):
        if not is_staff(ctx.author):
            return await ctx.send("❌ Apenas staff pode usar este comando.")
        cat = categoria.strip().title()
        allowed = ["Atributagem", "Agilidade", "Resistência", "Conhecimento", "Manejo De Arma", "Manejo de Arma"]
        if cat not in allowed:
            return await ctx.send(f"❌ Categoria inválida. Use: {', '.join([c for c in allowed])}")
        nivel = max(0, min(4, int(nivel)))
        # normaliza Manejo de Arma
        if cat.lower() == "manejo de arma":
            cat = "Manejo de Arma"
        # upsert
        self.c.execute("SELECT nivel FROM treinos WHERE user_id=? AND categoria=?", (alvo.id, cat))
        r = self.c.fetchone()
        if r:
            self.c.execute("UPDATE treinos SET nivel=? WHERE user_id=? AND categoria=?", (nivel, alvo.id, cat))
        else:
            self.c.execute("INSERT INTO treinos(user_id, categoria, nivel) VALUES(?,?,?)", (alvo.id, cat, nivel))
        self.conn.commit()
        await ctx.send(f"✅ Treino **{cat}** de {alvo.display_name} definido para nível {nivel}/4.")

    @commands.command(name="remove_treino")
    async def remove_treino(self, ctx, alvo: discord.Member, *, categoria: str):
        if not is_staff(ctx.author):
            return await ctx.send("❌ Apenas staff pode usar este comando.")
        cat = categoria.strip().title()
        if cat.lower() == "manejo de arma":
            cat = "Manejo de Arma"
        self.c.execute("SELECT nivel FROM treinos WHERE user_id=? AND categoria=?", (alvo.id, cat))
        r = self.c.fetchone()
        if not r:
            return await ctx.send("⚠️ Treino não encontrado para este usuário.")
        nivel_atual = int(r["nivel"])
        novo = max(0, nivel_atual - 1)
        self.c.execute("UPDATE treinos SET nivel=? WHERE user_id=? AND categoria=?", (novo, alvo.id, cat))
        self.conn.commit()
        await ctx.send(f"✅ Treino **{cat}** de {alvo.display_name} reduzido para {novo}/4.")

    # ---------------- comandos staff para XP ----------------
    @commands.command(name="darponto")
    async def dar_ponto(self, ctx, *, args: str):
        if not is_staff(ctx.author):
            return await ctx.send("❌ Apenas staff pode usar este comando.")
        try:
            pattern = r"(\d+)\s+<@!?(\d+)>"
            matches = re.findall(pattern, args)
            if not matches:
                return await ctx.send("❌ Formato inválido. Use: `!darponto 2 @usuario, 3 @usuario2`")
            updates = []
            for xp_str, user_id in matches:
                xp = int(xp_str)
                user_id = int(user_id)
                self.c.execute("SELECT xp FROM fichas WHERE user_id=?", (user_id,))
                row = self.c.fetchone()
                if not row:
                    continue
                novo_xp = (row["xp"] or 0) + xp
                self.c.execute("UPDATE fichas SET xp=? WHERE user_id=?", (novo_xp, user_id))
                novo_nivel = self._recalcular_nivel(user_id)
                updates.append((user_id, xp, novo_xp, novo_nivel))
            self.conn.commit()
            if updates:
                lines = [f"✅ <@{u[0]}> recebeu {u[1]} XP → Total: {u[2]} (Nível {u[3]})" for u in updates]
                await ctx.send("\n".join(lines))
            else:
                await ctx.send("⚠️ Nenhum usuário atualizado (verifique se possuem ficha).")
        except Exception:
            tb = traceback.format_exc()
            await self._log_error(ctx, tb)

    @commands.command(name="retirarponto")
    async def retirar_ponto(self, ctx, *, args: str):
        if not is_staff(ctx.author):
            return await ctx.send("❌ Apenas staff pode usar este comando.")
        try:
            pattern = r"(\d+)\s+<@!?(\d+)>"
            matches = re.findall(pattern, args)
            if not matches:
                return await ctx.send("❌ Formato inválido. Use: `!retirarponto 2 @usuario, 3 @usuario2`")
            updates = []
            for xp_str, user_id in matches:
                xp = int(xp_str)
                user_id = int(user_id)
                self.c.execute("SELECT xp FROM fichas WHERE user_id=?", (user_id,))
                row = self.c.fetchone()
                if not row:
                    continue
                novo_xp = max(0, (row["xp"] or 0) - xp)
                self.c.execute("UPDATE fichas SET xp=? WHERE user_id=?", (novo_xp, user_id))
                novo_nivel = self._recalcular_nivel(user_id)
                updates.append((user_id, xp, novo_xp, novo_nivel))
            self.conn.commit()
            if updates:
                lines = [f"⚠️ <@{u[0]}> perdeu {u[1]} XP → Total: {u[2]} (Nível {u[3]})" for u in updates]
                await ctx.send("\n".join(lines))
            else:
                await ctx.send("⚠️ Nenhum usuário atualizado (verifique se possuem ficha).")
        except Exception:
            tb = traceback.format_exc()
            await self._log_error(ctx, tb)

# -------------------- SETUP --------------------
async def setup(bot):
    await bot.add_cog(FichaWizard(bot))
