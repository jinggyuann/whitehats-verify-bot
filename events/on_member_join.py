import config
import discord

# --- CONFIGURATION ---
WHITEHACKS_GUILD_ID = config.WHITEHACKS_GUILD_ID

# ⚠️ PLEASE REPLACE THESE WITH THE ACTUAL CHANNEL IDS FOR THE WHITEHACKS SERVER
WHITEHACKS_WELCOME_CHANNEL_ID = config.WHITEHACKS_WELCOME_CHANNEL_ID # Channel where the embed is sent
WHITEHACKS_VERIFY_CHANNEL_ID = config.WHITEHACKS_VERIFY_CHANNEL_ID   # Channel mentioned in the prompt

def setup(client):
    @client.event
    async def on_member_join(member: discord.Member):
        
        # =========================================================================
        #  ROUTING LOGIC
        # =========================================================================
        
        if member.guild.id == WHITEHACKS_GUILD_ID:
            await handle_whitehacks_welcome(member)
        else:
            await handle_legacy_welcome(member)

    # =========================================================================
    #  NEW IMPLEMENTATION: WHITEHACKS 2026
    # =========================================================================
    async def handle_whitehacks_welcome(member: discord.Member):
        username = str(member)
        user_id = member.id
        avatar_url = member.display_avatar.url
        
        welcome_channel = member.guild.get_channel(WHITEHACKS_WELCOME_CHANNEL_ID)
        verify_channel = member.guild.get_channel(WHITEHACKS_VERIFY_CHANNEL_ID)

        if welcome_channel and welcome_channel.permissions_for(member.guild.me).send_messages:
            embed = discord.Embed(
                title=f"Welcome to Whitehacks 2026, {str(member)}! ",
                description=f"{member.mention} has joined the server. There are {member.guild.member_count} others here!",
                color=discord.Color.greyple()
            )

            embed.add_field(name="Username", value=username, inline=True)
            embed.add_field(name="User ID", value=user_id, inline=True)
            embed.set_thumbnail(url=avatar_url)
            embed.set_footer(
                text="Whitehats website: https://whitehats.computing.smu.edu.sg/",
                icon_url=member.guild.icon.url if member.guild.icon else None
            )

            await welcome_channel.send(
                content=f"Hi there, {member.mention}! Welcome to WhiteHats, please verify your identity by heading to {verify_channel.mention}",
                embed=embed
                ) 
            
            # Added a safety check here just in case verify_channel is None (e.g. testing in other servers)
            if verify_channel:
                await verify_channel.send(f"{member.mention}, verify here!", delete_after=10)

    # =========================================================================
    #  LEGACY IMPLEMENTATION (Original Code)
    # =========================================================================
    async def handle_legacy_welcome(member: discord.Member):
        username = str(member)            
        user_id = member.id
        avatar_url = member.display_avatar.url 

        #verify channel 
        verify_channel = member.guild.get_channel(config.LEGACY_VERIFY_CHANNEL_ID)
        welcome_channel = member.guild.get_channel(config.LEGACY_WELCOME_CHANNEL_ID)

        if welcome_channel and welcome_channel.permissions_for(member.guild.me).send_messages:
            embed = discord.Embed(
                title=f"Welcome to WhiteHats, {str(member)}! ",
                description=f"{member.mention} has joined the server. There are {member.guild.member_count} others here!",
                color=discord.Color.greyple()
            )

            embed.add_field(name="Username", value=username, inline=True)
            embed.add_field(name="User ID", value=user_id, inline=True)
            embed.set_thumbnail(url=avatar_url)
            embed.set_footer(
                text="WhiteHats website: https://whitehats.scis.smu.edu.sg/",
                icon_url=member.guild.icon.url if member.guild.icon else None
            )

            await welcome_channel.send(
                content=f"Hi there, {member.mention}! Welcome to WhiteHats, please verify your identity by heading to {verify_channel.mention}",
                embed=embed
                ) 
            
            # Added a safety check here just in case verify_channel is None (e.g. testing in other servers)
            if verify_channel:
                await verify_channel.send(f"{member.mention}, verify here!", delete_after=10)