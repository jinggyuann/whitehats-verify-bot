import discord
import os
import json
import importlib
from dotenv import load_dotenv
from errorHandler import ErrorHandler


# ────────────── Initialization ──────────────
load_dotenv()
bot_token = os.getenv("BOT_TOKEN")

root = os.path.abspath(os.path.dirname(__file__))
settings_path = os.path.join(root, "settings.json")

import os
import json

# ────────────── settings loader  ──────────────
from settings_loader import settingsRetrieve
PREFIX = settingsRetrieve("prefix")
DB_NAME = settingsRetrieve("database")

if DB_NAME != "main" and DB_NAME != "test":
    raise RuntimeError("The database setting in settings.json can only be either 'main' or 'test'.")

# ────────────── Client creation ──────────────
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

client = discord.Client(intents=intents)

# setting client prefix, can be accessed anywhere via client.prefix
client.prefix = PREFIX
client.database = DB_NAME
client.commands = {}
client.errHandler = ErrorHandler


# ────────────── Commands loading system ──────────────
commands_dir = os.path.join(os.path.dirname(__file__), "commands")
for category in os.listdir(commands_dir):
    cat_path = os.path.join(commands_dir, category)
    if not os.path.isdir(cat_path) or category.startswith("__"):
        continue

    for filename in os.listdir(cat_path):
        if not filename.endswith(".py") or filename.startswith("__"):
            continue

        mod_name = f"commands.{category}.{filename[:-3]}"
        module   = importlib.import_module(mod_name)

        # each module must define at least:
        #   name: str = the command trigger
        #   async def execute(client, message, args)
        cmd_name = getattr(module, "cmd_name", filename[:-3])
        if hasattr(module, "execute"):
            client.commands[cmd_name] = module
print(f"[INFO] Loaded commands: {list(client.commands.keys())}")


# ────────────── Events loading system ──────────────
for filename in os.listdir("./events"):
    if filename.endswith(".py") and not filename.startswith("__"):
        mod_name = f"events.{filename[:-3]}"
        module = importlib.import_module(mod_name)
        if hasattr(module, "setup"):
            module.setup(client)


client.run(bot_token)
