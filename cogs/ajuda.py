# cogs/ajuda.py
import discord
from discord.ext import commands
import logging
import traceback
import os
import difflib

LOGFILE = "ajuda_debug.log"

# logger
logger = logging.getLogger("ajuda")
logger.setLevel(logging.DEBUG)
if not logger.handlers:
    fh = logging.FileHandler(LOGFILE, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fmt = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    fh.setFormatter(fmt)
    logger.addHandler(fh)


def short_tb(tb: str, max_chars: int = 1500) -> str:
    """Encurta traceback para mensagem no Discord."""
    if not tb:
        return "Sem traceback."
    return tb if len(tb) <= max_chars else tb[: max_chars - 200] + "\n\n...[trace truncated]..."


def detect_prefix(bot) -> str:
    """
    Tenta descobrir o prefix configurado no bot.
    Se não for possível (callable, etc.), retorna '!' como fallback.
    """
    pref = getattr(bot, "command_prefix", "!")
    try:
        if callable(pref):
            return "!"
        if isinstance(pref, (list, tuple)):
            return str(pref[0]) if pref else "!"
        return str(pref)
    except Exception:
        return "!"


class Ajuda(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="ajuda")
    async def ajuda(self, ctx, comando: str = None):
        """
        Comando de ajuda personalizado.
        Uso:
            !ajuda               -> lista resumida por categoria
            !ajuda <comando>     -> detalhes do comando
        """
        try:
            prefix = detect_prefix(self.bot)

            cores = {
                "economia": discord.Color.gold(),
                "fichas": discord.Color.dark_green(),
                "inventario": discord.Color.blue(),
                "loja": discord.Color.purple(),
                "marcos": discord.Color.orange(),
                "treinos": discord.Color.dark_magenta(),
                "pontos": discord.Color.teal(),
                "default": discord.Color.dark_teal(),
            }

            comandos_info = {
                # Economia
                "adddinheiro": {"titulo": "💰 adddinheiro", "desc": "Adiciona Yens a um jogador (exige confirmação).",
                                "uso": "`{pfx}adddinheiro @usuário <valor>`", "ex": "`{pfx}adddinheiro @Ninja 100000`",
                                "perm": "Staff", "categoria": "economia"},
                "retirardinheiro": {"titulo": "💸 retirardinheiro", "desc": "Remove Yens de um jogador (exige confirmação).",
                                   "uso": "`{pfx}retirardinheiro @usuário <valor>`", "ex": "`{pfx}retirardinheiro @Ninja 50000`",
                                   "perm": "Staff", "categoria": "economia"},
                "transferir": {"titulo": "🔁 transferir", "desc": "Transfere Yens entre jogadores (exige confirmação).",
                               "uso": "`{pfx}transferir @alvo <valor>`", "ex": "`{pfx}transferir @Amigo 20000`",
                               "perm": "Todos", "categoria": "economia"},

                # Fichas
                "novopj": {"titulo": "📜 novopj", "desc": "Cria uma ficha para o jogador mencionado (wizard de perguntas).",
                           "uso": "`{pfx}novopj @usuário`", "ex": "`{pfx}novopj @Jogador`",
                           "perm": "Staff", "categoria": "fichas"},
                "editar": {"titulo": "✏️ editar", "desc": "Edita a ficha de um jogador (abre wizard).",
                           "uso": "`{pfx}editar @usuário`", "ex": "`{pfx}editar @Jogador`",
                           "perm": "Staff", "categoria": "fichas"},
                "ficha": {"titulo": "📄 ficha", "desc": "Mostra a ficha de um jogador ou sua própria ficha.",
                          "uso": "`{pfx}ficha [@usuário]`", "ex": "`{pfx}ficha @Jogador` ou `{pfx}ficha`",
                          "perm": "Todos", "categoria": "fichas"},

                # Inventário
                "inv": {"titulo": "🎒 inv", "desc": "Mostra o inventário do autor ou de outro usuário.",
                        "uso": "`{pfx}inv [@usuário]`", "ex": "`{pfx}inv` ou `{pfx}inv @Jogador`",
                        "perm": "Todos", "categoria": "inventario"},
                "additem": {"titulo": "➕ additem", "desc": "Adiciona qualquer item ao inventário de um usuário.",
                            "uso": "`{pfx}additem @usuário <quantidade> <categoria> <item>`",
                            "ex": "`{pfx}additem @Luffy 1 Armas Katana`", "perm": "Staff", "categoria": "inventario"},
                "retiraritem": {"titulo": "➖ retiraritem", "desc": "Remove qualquer item do inventário de um usuário.",
                                "uso": "`{pfx}retiraritem @usuário <quantidade> <categoria> <item>`",
                                "ex": "`{pfx}retiraritem @Zoro 1 Armas Katana`", "perm": "Staff", "categoria": "inventario"},
                "dar_iniciais": {"titulo": "🎁 dar_iniciais", "desc": "Entrega equipamentos iniciais (pré-definidos) a um jogador.",
                                 "uso": "`{pfx}dar_iniciais @usuário`", "ex": "`{pfx}dar_iniciais @Novato`",
                                 "perm": "Staff", "categoria": "inventario"},
                "trocar": {"titulo": "🔄 trocar", "desc": "Troca itens e/ou Yens com confirmação.",
                           "uso": "`{pfx}trocar @usuario 2 Espada, 1000y, 1 Poção`",
                           "ex": "`{pfx}trocar @MigueK 1 Katana, 5000y`", "perm": "Todos", "categoria": "inventario"},

                # Loja
                "loja": {"titulo": "🏬 loja", "desc": "Abre a loja com páginas por categoria.",
                         "uso": "`{pfx}loja`", "ex": "`{pfx}loja`", "perm": "Todos", "categoria": "loja"},
                "comprar": {"titulo": "🛒 comprar", "desc": "Compra itens da loja. Suporta múltiplos itens (2x Item, 1x Outro).",
                            "uso": "`{pfx}comprar 2x Uniforme P, 1x Ácido`",
                            "ex": "`{pfx}comprar 3x Algema, 1x Uniforme P +3`", "perm": "Todos", "categoria": "loja"},
                "vender": {"titulo": "💱 vender", "desc": "Vende itens do inventário por 50% do valor da loja.",
                           "uso": "`{pfx}vender 1x Katana, 2x Poção`", "ex": "`{pfx}vender 1x Uniforme P +3`",
                           "perm": "Todos", "categoria": "loja"},

                # Marcos
                "marcos": {"titulo": "🏅 marcos", "desc": "Mostra os marcos alcançados pelo jogador.",
                           "uso": "`{pfx}add_marco [@usuário] <tipo>`", "ex": "`{pfx}add_marco @Jogador Simples`",
                           "perm": "Staff", "categoria": "marcos"},

                # Treinos
                "treinar": {"titulo": "💪 treinar", "desc": "Realiza um treino para ganhar experiência ou pontos.",
                            "uso": "`{pfx}add_treino [@usuário] <tipo>`", "ex": "`{pfx}add_treino @Jogador Agilidade`", "perm": "Staff", "categoria": "treinos"},

                # Pontos
                "pontos": {"titulo": "🔹 pontos", "desc": "Mostra os pontos acumulados pelo jogador.",
                           "uso": "`{pfx}add_ponto <qnt> [@usuário]`", "ex": "`{pfx}add_pontos 2 @Jogador`",
                           "perm": "Todos", "categoria": "pontos"},
            }

            # Se pediu um comando específico -> mostra detalhes
            if comando:
                chave = comando.lower().strip()
                # remove prefix se o usuário colocou
                if chave.startswith(prefix):
                    chave = chave[len(prefix):].strip()
                if chave in comandos_info:
                    info = comandos_info[chave]
                    cor = cores.get(info.get("categoria", "default"), cores["default"])
                    embed = discord.Embed(
                        title=info["titulo"],
                        description=info["desc"],
                        color=cor,
                    )
                    uso = info.get("uso", "").format(pfx=prefix)
                    ex = info.get("ex", "").format(pfx=prefix)
                    embed.add_field(name="Uso", value=uso or "—", inline=False)
                    embed.add_field(name="Exemplo", value=ex or "—", inline=False)
                    embed.add_field(name="Permissão", value=info.get("perm", "Todos"), inline=False)
                    await ctx.send(embed=embed)
                else:
                    # tentativa de sugestão
                    possiveis = difflib.get_close_matches(chave, comandos_info.keys(), n=3, cutoff=0.5)
                    sugest = f"Não encontrei `{comando}`."
                    if possiveis:
                        sugest += " Talvez você quis dizer: " + ", ".join(f"`{p}`" for p in possiveis)
                    await ctx.send(embed=discord.Embed(title="❌ Comando não encontrado", description=sugest, color=discord.Color.red()))
                return

            # Lista resumida por categoria
            agrupado = {}
            for key, info in comandos_info.items():
                cat = info.get("categoria", "default")
                agrupado.setdefault(cat, []).append((info["titulo"], info["uso"].format(pfx=prefix)))

            embed = discord.Embed(
                title="🧭 Guia — Sombras & Glicínias",
                description=f"Use `{prefix}ajuda <comando>` para ver detalhes.\nExemplos e permissões estão nos detalhes.",
                color=cores["default"],
            )

            for cat, itens in agrupado.items():
                texto = "\n".join([f"{titulo} — {uso}" for titulo, uso in itens])
                embed.add_field(name=cat.capitalize(), value=texto, inline=False)

            await ctx.send(embed=embed)

        except Exception as exc:
            tb = traceback.format_exc()
            logger.exception("Erro no comando ajuda:\n" + tb)
            short = short_tb(tb)
            embed = discord.Embed(title="❌ Erro ao executar comando de ajuda", color=discord.Color.red())
            embed.add_field(name="Erro", value=f"```py\n{short}\n```", inline=False)
            embed.add_field(name="O que fazer", value=f"Ver logs completos em `{os.path.abspath(LOGFILE)}`", inline=False)
            await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Ajuda(bot))
