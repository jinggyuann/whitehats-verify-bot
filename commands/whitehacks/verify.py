cmd_name = "verify"
import config
import discord
import time
from database.handler import db

DB_PREFIX      = "Whitehacks2026"
PARTICIPANT_ROLE_ID = config.PARTICIPANT_ROLE_ID
EXCO_ROLE_ID        = config.EXCO_ROLE_ID
DIRECTOR_ROLE_ID    = config.DIRECTOR_ROLE_ID

async def execute(client, message, args):
    try:
        # =========================================================================
        #  PERMISSION CHECK: Exco OR Director only
        # =========================================================================
        author_role_ids = [role.id for role in message.author.roles]
        is_authorised   = (EXCO_ROLE_ID in author_role_ids) or (DIRECTOR_ROLE_ID in author_role_ids)

        if not is_authorised:
            return await message.channel.send("❌ Permission denied. Exco and Directors only.", delete_after=5)

        # =========================================================================
        #  ARG VALIDATION
        # =========================================================================
        if not args or len(args) != 1:
            return await message.channel.send(
                "❌ Invalid usage. Please provide exactly one email address.\n"
                "**Usage:** `.verify <email>`",
                delete_after=10
            )

        target_email = args[0].strip().lower()

        if "@" not in target_email or "." not in target_email:
            return await message.channel.send(
                f"❌ `{target_email}` does not appear to be a valid email address.",
                delete_after=5
            )

        # =========================================================================
        #  STEP 1: Find participant in DB
        # =========================================================================
        participants = db.get(f"{DB_PREFIX}.participants") or []

        matched = next(
            (p for p in participants if (p.get("Email") or "").strip().lower() == target_email),
            None
        )

        if not matched:
            embed = discord.Embed(
                title="❌ Participant Not Found",
                description=f"No registered participant found with email `{target_email}`.\nEnsure they are registered in the database before verifying.",
                color=discord.Color.red()
            )
            return await message.channel.send(embed=embed)

        real_name     = matched.get("Full Name") or "Unknown"
        real_email    = matched.get("Email") or target_email
        discord_uname = (matched.get("Discord") or "").strip().lower()

        # =========================================================================
        #  STEP 2: Check if already verified via identities
        # =========================================================================
        all_identities = db.get(f"{DB_PREFIX}.identities") or {}

        already_verified_id = None
        for discord_id, identity in all_identities.items():
            if identity.get("email", "").lower() == target_email:
                already_verified_id = discord_id
                break

        if already_verified_id:
            embed = discord.Embed(
                title="⚠️ Already Verified",
                description=f"**{real_name}** (`{real_email}`) is already verified.\nLinked to <@{already_verified_id}>.",
                color=discord.Color.orange()
            )
            embed.set_footer(text=f"Whitehacks 2026 | Checked by {message.author}")
            return await message.channel.send(embed=embed)

        # =========================================================================
        #  STEP 3: Locate the Discord member in the guild
        # =========================================================================
        # Try to find by username stored in the participants DB entry
        target_member = None

        if discord_uname:
            target_member = discord.utils.find(
                lambda m: m.name.lower() == discord_uname,
                message.guild.members
            )

        if not target_member:
            embed = discord.Embed(
                title="❌ Discord Member Not Found",
                description=(
                    f"Participant **{real_name}** (`{real_email}`) was found in the database,\n"
                    f"but their Discord account (`{discord_uname or 'N/A'}`) could not be located in this server.\n\n"
                    f"They may not have joined the server yet."
                ),
                color=discord.Color.red()
            )
            embed.set_footer(text=f"Whitehacks 2026 | Actioned by {message.author}")
            return await message.channel.send(embed=embed)

        # =========================================================================
        #  STEP 4: Double-check the member isn't already verified via their DB key
        # =========================================================================
        if db.get(f"{DB_PREFIX}.{target_member.id}.verified"):
            embed = discord.Embed(
                title="⚠️ Already Verified",
                description=f"**{real_name}** (`{real_email}`) is already marked as verified in the database.\nLinked to {target_member.mention}.",
                color=discord.Color.orange()
            )
            embed.set_footer(text=f"Whitehacks 2026 | Checked by {message.author}")
            return await message.channel.send(embed=embed)

        # =========================================================================
        #  STEP 5: Apply Verification
        # =========================================================================

        # 1. Assign participant role
        participant_role = message.guild.get_role(PARTICIPANT_ROLE_ID)
        if participant_role:
            await target_member.add_roles(participant_role, reason=f"Manual verify by {message.author}")

        # 2. Save verified state (mirrors what the bot does on self-verification)
        db.set(f"{DB_PREFIX}.{target_member.id}.verified", True)
        db.set(f"{DB_PREFIX}.identities.{target_member.id}", {
            "name":  real_name,
            "email": real_email
        })

        # 3. Clean up any dangling temp keys in case they started the flow before
        for key in ["temp_code", "temp_expiry", "temp_name", "temp_email", "email_cooldown"]:
            db.delete(f"{DB_PREFIX}.{target_member.id}.{key}")

        # =========================================================================
        #  STEP 6: Success Embed
        # =========================================================================
        embed = discord.Embed(
            title="✅ Manual Verification Successful",
            description=f"{target_member.mention} has been verified and granted the participant role.",
            color=discord.Color.green()
        )
        embed.add_field(name="👤 Full Name",  value=f"`{real_name}`",  inline=True)
        embed.add_field(name="📧 Email",      value=f"`{real_email}`", inline=True)
        embed.add_field(name="💬 Discord",    value=f"`{discord_uname}`", inline=True)
        embed.add_field(
            name="🏷️ Team",
            value=f"`{matched.get('Team Name', 'N/A')}`",
            inline=True
        )
        embed.add_field(
            name="🔐 Role Assigned",
            value=participant_role.mention if participant_role else "`Role not found`",
            inline=True
        )
        embed.set_footer(text=f"Whitehacks 2026 | Actioned by {message.author}")
        embed.set_thumbnail(url=target_member.display_avatar.url)

        await message.channel.send(embed=embed)
        print(f"[MANUAL VERIFY] {message.author} verified {real_name} ({real_email}) → Discord: {target_member}")

    except Exception as e:
        await client.errHandler(client, message, e)