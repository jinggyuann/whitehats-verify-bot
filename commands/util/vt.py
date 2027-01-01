cmd_name = "vt"
from errorHandler import ErrorHandler
import discord
from functions import permissionCheck

async def execute(client, message, args):
    try:
        if not permissionCheck(message, 'administrator'):
            return True
        else:
            # inside your execute(client, message, args)
            embed = discord.Embed(
                title="WhiteHats verification system",
                description="Please click the button down below to verify your email address. This process is done to ensure you possess the correct clearence to enter the following pages. Should you encounter any issues, feel free to contact our tech team for help. Thank you!",
                color=discord.Color.greyple()
            )
            embed.set_footer(
                text="Visit WhiteHats: https://whitehats.scis.smu.edu.sg/",
                icon_url=message.guild.icon.url if message.guild.icon else None
            )
            embed.set_author(
                name="WhiteHats 2025",
                url=message.guild.icon.url if message.guild.icon else None
            )
            embed.set_thumbnail(url=message.guild.icon.url if message.guild.icon else None)

            view = discord.ui.View(timeout=None)  # persistent-ready
            button = discord.ui.Button(
                label="Verify here",
                style=discord.ButtonStyle.green,
                custom_id="verify",  # must be set for interactions
                disabled=False
            )
            view.add_item(button)
            await message.channel.send(embed=embed, view=view)

    except Exception as e:
        await client.errHandler(client, message, e)
