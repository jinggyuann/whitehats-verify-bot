cmd_name = "ping"
from errorHandler import ErrorHandler
async def execute(client, message, args):
    try:
        before = message.created_at.timestamp()
        sent   = await message.channel.send("Pong!")
        after  = sent.created_at.timestamp()

        # edit the reply to include ping time
        latency_ms = round((after - before) * 1000)
        await sent.edit(content=f"Pong! 🏓 `{latency_ms}ms`")
    except Exception as e:
        await client.errHandler(client, message, e)




