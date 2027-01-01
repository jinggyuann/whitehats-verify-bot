cmd_name = "prefix"
from database.handler import db
from functions import permissionCheck
async def execute(client, message, args):
    try:
        if args[0] == "set" and args[1]:
            if len(args[1]) < 5 and len(args[1]) > 0:
                if permissionCheck(message, "manage_guild"):
                    db.set(f"{message.guild.id}.prefix", str(args[1]))
                    await message.reply(f"The prefix for **{message.guild.name}** has been set to `{db.get(f'{message.guild.id}.prefix')}`")
                else:
                    return await message.reply("You do not have the relevant permissions to execute this command.")
            else:
                return await message.reply("The prefix should be between `1 to 4 characters long`.")
        elif args[0] == "set" and args[1] == None:
            await message.reply("Please include a prefix you wish to set.")
        else:
            await message.reply(f"My prefix for **{message.guild.name}** is `{db.get(f'{message.guild.id}.prefix') or client.prefix}`")
    except Exception as e:
        await client.errHandler(client, message, e)

