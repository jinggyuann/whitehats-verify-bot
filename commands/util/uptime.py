cmd_name = "uptime"

async def execute(client, message, args):
    try:
        from datetime import datetime

        # 1) Calculate delta
        now    = datetime.utcnow()
        started= getattr(client, "login_time", None)
        if not started:
            return await message.channel.send("Uptime data unavailable.")

        delta = now - started
        total_seconds = int(delta.total_seconds())

        days    = total_seconds // 86400
        hours   = (total_seconds % 86400) // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60

        parts = []
        if days   > 0: parts.append(f"`{days}`d")
        if hours  > 0: parts.append(f"`{hours}`h")
        if minutes> 0: parts.append(f"`{minutes}`m")
        parts.append(f"`{seconds}`s")

        uptime_str = " ".join(parts)

        await message.channel.send(f"⏱️ Uptime: {uptime_str}")
    except Exception as e:
        await client.errHandler(client, message, e)

