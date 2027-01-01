import config
import discord

cmd_name = "panel"

async def execute(client, message, args):
    try:
        # 1. Security: Ensure only Admins can spawn the panel
        if not message.author.guild_permissions.administrator:
            # Optional: Delete the attempt silently or warn
            return await message.delete()

        # 2. Create the Embed
        embed = discord.Embed(
            title="🛡️ Whitehacks 2026 Verification",
            description=(
                "Welcome to **Whitehacks 2026**! To access the event channels and participate, "
                "you must verify your identity.\n\n"
                "**Instructions:**\n"
                "1. Click the **Verify** button below.\n"
                "2. Enter your **Full Name** and **Registered Email**.\n"
                "3. Check your email for a 6-digit code.\n"
                f"4. Submit the code to claim your <@&{config.PARTICIPANT_ROLE_ID}> role."
            ),
            color=0x00ff00 # Hacker Green
        )
        
        # Add server icon if available
        if message.guild.icon:
            embed.set_thumbnail(url=message.guild.icon.url)
            
        embed.set_footer(text="Whitehacks 2026 • SMU Whitehats • All rights reserved")

        # 3. Create the View (Buttons)
        # timeout=None is crucial so the buttons don't "die" visually, 
        # though the actual logic is handled in on_interaction.py
        view = discord.ui.View(timeout=None) 

        # Verify Button (Green)
        verify_btn = discord.ui.Button(
            label="Verify Identity",
            style=discord.ButtonStyle.green,
            custom_id="verify",
            emoji="🔐"
        )
        
        # Support Button (Grey)
        support_btn = discord.ui.Button(
            label="Get Support",
            style=discord.ButtonStyle.grey,
            custom_id="verify_support",
            emoji="🆘"
        )

        view.add_item(verify_btn)
        view.add_item(support_btn)

        # 4. Send the panel
        await message.channel.send(embed=embed, view=view)

        # 5. Clean up the command message (hide the evidence)
        await message.delete()

    except Exception as e:
        await client.errHandler(client, message, e)