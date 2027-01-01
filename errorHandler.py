import discord
from discord import Embed, Colour
from datetime import datetime
async def ErrorHandler(client, message, errcode):
    prefix = client.prefix
    embed = Embed(
        title="An error has occured!",
        description=f"An internal error has occured when the command was ran. Please report the following error code to our developers via the `{prefix}report` command. Thank you for your cooperation and sorry for the inconvenience caused.",
        color=Colour.red(),
        timestamp=datetime.now(),
    )

    embed.set_footer(text=f"Error code: {errcode}")

    if isinstance(message, discord.Interaction):
        await message.send_message(embed=embed, ephemeral=True)
    elif isinstance(message, discord.Message):
        await message.reply(embed=embed)
    else:
        raise TypeError("Unsupported message type")

