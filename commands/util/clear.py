cmd_name = "clear"
from errorHandler import ErrorHandler
from functions import permissionCheck

async def execute(client, message, args):
    try:
        if not permissionCheck(message, 'administrator'):
            return True
        else:
            amt = int(args[0])
            if amt > 0 and amt < 1000:
                try:
                    await message.channel.purge(limit=amt)
                except Exception as e:
                    print(e)
            else:
                await message.channel.send("Invalid input, please enter an integer between 1 and 999", delete_after=3)
    except Exception as e:
        await client.errHandler(client, message, e)
