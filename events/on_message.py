from __future__ import annotations

import os
import json

class Args:
    def __init__(self, raw: str):
        self.raw = raw
        self.list = raw.split() if raw else []

    def __getitem__(self, index: int) -> str | None:
        try:
            return self.list[index]
        except IndexError:
            return None

    def __len__(self) -> int:
        return len(self.list)

    def __iter__(self):
        return iter(self.list)

    def __str__(self) -> str:
        return self.raw

    def __repr__(self) -> str:
        return repr(self.list)


def setup(client):
    @client.event
    async def on_message(message):
        from database.handler import db
        if message.author == client.user:
            return
        
        #initialize prefix
        prefix = db.get(f"{message.guild.id}.prefix") or client.prefix


        content = message.content.strip()
        if not content.startswith(prefix):
            return
        
        body = content[len(prefix):].strip()
        if not body: return

        parts = body.split(None, 1)
        cmd = parts[0].lower()
        raw_args = parts[1] if len(parts) > 1 else ""

        argument = Args(raw_args)
        cmd_mod = client.commands.get(cmd)
        if not cmd_mod:
            return

        try:
            await cmd_mod.execute(client, message, argument)
        except Exception as e:
            await client.errHandler(client, message, e)


