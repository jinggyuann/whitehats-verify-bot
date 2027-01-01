import discord
from datetime import datetime

def setup(client):
    @client.event
    async def on_ready():
        client.login_time = datetime.now()

        print(f"[SUCCESS] Logged in as {client.user}.")
        print(f"[INFO] Log in timestamp: {client.login_time.isoformat()}")
        print(f"[INFO] Bot database server: {client.database}")
        await client.change_presence(
            activity=discord.Game(name=f"{client.prefix}help"),
            status=discord.Status.idle
        )
