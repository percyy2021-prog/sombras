# bot.py
import os
import asyncio
import discord
from discord.ext import commands

TOKEN = "SEU_TOKEN_AQUI"

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="$", intents=intents, help_command=None)

@bot.event
async def on_ready():
    print(f"🤖 Bot conectado como: {bot.user} (id: {bot.user.id})")
    print("------")

async def load_cogs():
    # lista de cogs para carregar
    extensions = [
        "cogs.ficha",
        "cogs.inventario",
        "cogs.economia",
        "cogs.loja",
        "cogs.ajuda"
    ]
    for ext in extensions:
        try:
            await bot.load_extension(ext)
            print(f"Loaded: {ext}")
        except Exception as e:
            print(f"Failed to load {ext}: {e}")

async def main():
    await load_cogs()
    await bot.start(TOKEN)

if __name__ == "__main__":
    asyncio.run(main())
