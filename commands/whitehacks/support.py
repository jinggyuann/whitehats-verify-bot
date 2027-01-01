import discord

cmd_name = "support"

async def execute(client, message, args):
    try:
        # Security: Admins only
        if not message.author.guild_permissions.administrator:
            return await message.delete()

        # 1. Create the Embed
        embed = discord.Embed(
            title="🛠️ General Support",
            description=(
                "Need help with something else?\n"
                "Click the button below to open a **General Support Ticket**.\n\n"
                "**Note:** This is for verified participants only."
            ),
            color=0x3498db # Blue
        )
        
        if message.guild.icon:
            embed.set_thumbnail(url=message.guild.icon.url)
            
        embed.set_footer(text="Whitehacks 2026 • Support System")

        # 2. Create the View
        view = discord.ui.View(timeout=None) 

        support_btn = discord.ui.Button(
            label="Open Support Ticket",
            style=discord.ButtonStyle.primary, # Blurple
            custom_id="general_support",
            emoji="📩"
        )
        
        view.add_item(support_btn)

        # 3. Send and Clean up
        await message.channel.send(embed=embed, view=view)
        await message.delete()

    except Exception as e:
        await client.errHandler(client, message, e)