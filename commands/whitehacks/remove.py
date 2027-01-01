cmd_name = "remove"
import config
import discord
from functions import permissionCheck
from database.handler import db

DB_PREFIX           = "Whitehacks2026"
PARTICIPANT_ROLE_ID = config.PARTICIPANT_ROLE_ID

async def execute(client, message, args):
    try:
        if not permissionCheck(message, 'administrator'):
            return await message.channel.send("❌ Permission denied. Administrators only.", delete_after=5)

        if not args:
            return await message.channel.send(
                "❌ Please provide at least one email address to remove.\n"
                "**Usage:** `.remove <email> [discord_username]`",
                delete_after=10
            )

       # =========================================================================
        #  PARSE ARGS
        #  Supports: .remove <email>
        #            .remove <email> <discord_username>
        #            .remove <email> <discord_username> <team name>  (spaces allowed)
        # =========================================================================
        target_email   = args[0].strip().lower()
        discord_filter = args[1].strip().lower() if len(args) > 1 else None
        team_filter    = " ".join(args[2:]).strip().lower() if len(args) > 2 else None

        if "@" not in target_email or "." not in target_email:
            return await message.channel.send(
                f"🚫 `{target_email}` does not appear to be a valid email address.",
                delete_after=5
            )

        # =========================================================================
        #  FETCH CURRENT DATABASE STATE
        # =========================================================================
        participants   = db.get(f"{DB_PREFIX}.participants") or []
        all_identities = db.get(f"{DB_PREFIX}.identities")   or {}

        email_to_discord_ids = {}
        for discord_id, identity in all_identities.items():
            e = identity.get("email", "").lower()
            if e:
                email_to_discord_ids.setdefault(e, []).append(discord_id)

        # =========================================================================
        #  FIND ALL MATCHING ENTRIES FOR THIS EMAIL
        # =========================================================================
        all_matched = [
            p for p in participants
            if (p.get("Email") or "").strip().lower() == target_email
        ]

        if not all_matched:
            embed = discord.Embed(
                title="❌ Not Found",
                description=f"No participant found with email `{target_email}`.",
                color=discord.Color.red()
            )
            return await message.channel.send(embed=embed)

        # =========================================================================
        #  STAGE 1: Multiple entries — require discord_filter
        # =========================================================================
        if len(all_matched) > 1 and not discord_filter:
            lines = []
            for i, p in enumerate(all_matched, start=1):
                lines.append(
                    f"`{i}.` **{p.get('Full Name') or 'N/A'}**\n"
                    f"┣ 💬 Discord: `{p.get('Discord') or 'N/A'}`\n"
                    f"┗ 🏷️ Team: `{p.get('Team Name') or 'N/A'}`"
                )
            embed = discord.Embed(
                title="⚠️ Multiple Entries Found",
                description=(
                    f"**{len(all_matched)} entries** share the email `{target_email}`.\n"
                    f"Please specify a Discord username to narrow down.\n\n"
                    f"**Usage:** `.remove {target_email} <discord_username>`\n\n"
                    + "\n\n".join(lines)
                ),
                color=discord.Color.yellow()
            )
            return await message.channel.send(embed=embed)

        # =========================================================================
        #  STAGE 2: Filter by discord username
        # =========================================================================
        if discord_filter:
            discord_matched = [
                p for p in all_matched
                if (p.get("Discord") or "").strip().lower() == discord_filter
            ]

            if not discord_matched:
                embed = discord.Embed(
                    title="❌ Entry Not Found",
                    description=(
                        f"Found **{len(all_matched)} entries** for `{target_email}`, "
                        f"but none matched Discord username `{discord_filter}`.\n\n"
                        f"Use `.remove {target_email}` to list all entries."
                    ),
                    color=discord.Color.red()
                )
                return await message.channel.send(embed=embed)

            # =====================================================================
            #  STAGE 3: Still multiple after discord filter — require team_filter
            # =====================================================================
            if len(discord_matched) > 1 and not team_filter:
                lines = []
                for i, p in enumerate(discord_matched, start=1):
                    lines.append(
                        f"`{i}.` **{p.get('Full Name', 'N/A')}**\n"
                        f"┣ 💬 Discord: `{p.get('Discord', 'N/A')}`\n"
                        f"┗ 🏷️ Team: `{p.get('Team Name', 'N/A')}`"
                    )
                embed = discord.Embed(
                    title="⚠️ Still Ambiguous",
                    description=(
                        f"**{len(discord_matched)} entries** share both email `{target_email}` "
                        f"and Discord username `{discord_filter}`.\n"
                        f"Please also specify the team name to uniquely identify the entry.\n\n"
                        f"**Usage:** `.remove {target_email} {discord_filter} <team name>`\n\n"
                        + "\n\n".join(lines)
                    ),
                    color=discord.Color.yellow()
                )
                return await message.channel.send(embed=embed)

            # Filter by team if provided
            if team_filter:
                team_matched = [
                    p for p in discord_matched
                    if (p.get("Team Name") or "").strip().lower() == team_filter
                ]
                if not team_matched:
                    embed = discord.Embed(
                        title="❌ Entry Not Found",
                        description=(
                            f"Found **{len(discord_matched)} entries** matching email `{target_email}` "
                            f"and Discord `{discord_filter}`, but none matched team `{team_filter}`.\n\n"
                            f"Use `.remove {target_email} {discord_filter}` to list them."
                        ),
                        color=discord.Color.red()
                    )
                    return await message.channel.send(embed=embed)
                target_entry = team_matched[0]
            else:
                target_entry = discord_matched[0]
        else:
            # Only one match — no filters needed
            target_entry = all_matched[0]

        target_discord_username = (target_entry.get("Discord") or "").strip().lower()
        target_name             = target_entry.get("Full Name") or "N/A"
        target_team             = target_entry.get("Team Name") or "N/A"

        # =========================================================================
        #  REMOVE FROM PARTICIPANTS LIST
        #  Use composite match to avoid deleting the wrong entry when emails overlap
        # =========================================================================
        participants = [
            p for p in participants
            if not (
                (p.get("Email")    or "").strip().lower()   == target_email and
                (p.get("Discord")  or "").strip().lower()   == target_discord_username and
                (p.get("Full Name") or "").strip().lower()  == (target_entry.get("Full Name") or "").strip().lower() and
                (p.get("Team Name") or "").strip().lower()  == target_team.strip().lower()
            )
        ]

        # =========================================================================
        #  REMOVE FROM IDENTITIES + STRIP ROLE
        #  Match the verified identity by BOTH email AND discord username
        # =========================================================================
        matched_discord_id = None
        for discord_id, identity in list(all_identities.items()):
            identity_email   = identity.get("email",        "").lower()
            identity_discord = identity.get("name",         "").lower()  # stored as name in identities

            # Cross-reference: email must match, and the Discord member username must match
            if identity_email == target_email:
                # Resolve the actual Discord member to compare username
                try:
                    member = message.guild.get_member(int(discord_id))
                    if member and member.name.lower() == target_discord_username:
                        matched_discord_id = discord_id
                        break
                except Exception:
                    pass

                # Fallback: if member not in server, match by stored name field
                if identity_discord == target_discord_username:
                    matched_discord_id = discord_id
                    break

        role_removed = False
        if matched_discord_id:
            # Remove from identities
            all_identities.pop(matched_discord_id, None)

            # Delete all DB keys tied to this Discord ID
            for key in [
                f"{DB_PREFIX}.{matched_discord_id}.verified",
                f"{DB_PREFIX}.{matched_discord_id}.temp_code",
                f"{DB_PREFIX}.{matched_discord_id}.temp_expiry",
                f"{DB_PREFIX}.{matched_discord_id}.temp_name",
                f"{DB_PREFIX}.{matched_discord_id}.temp_email",
                f"{DB_PREFIX}.{matched_discord_id}.email_cooldown",
                f"{DB_PREFIX}.{matched_discord_id}.active_ticket",
            ]:
                db.delete(key)

            # Strip the participant role from the correct member
            try:
                member = message.guild.get_member(int(matched_discord_id))
                if member:
                    participant_role = message.guild.get_role(PARTICIPANT_ROLE_ID)
                    if participant_role and participant_role in member.roles:
                        await member.remove_roles(
                            participant_role,
                            reason=f"Removed from system by {message.author}"
                        )
                        role_removed = True
            except Exception:
                pass

        # =========================================================================
        #  SAVE BACK TO DATABASE
        # =========================================================================
        db.set(f"{DB_PREFIX}.participants", participants)
        db.set(f"{DB_PREFIX}.identities",   all_identities)

        # =========================================================================
        #  RESULT EMBED
        # =========================================================================
        embed = discord.Embed(
            title="🗑️ Participant Removed",
            color=discord.Color.green()
        )
        embed.add_field(name="👤 Name",         value=f"`{target_name}`",               inline=True)
        embed.add_field(name="📧 Email",         value=f"`{target_email}`",              inline=True)
        embed.add_field(name="💬 Discord",       value=f"`{target_discord_username}`",   inline=True)
        embed.add_field(name="🏷️ Team",         value=f"`{target_team}`",               inline=True)
        embed.add_field(
            name="🔐 Verification Cleared",
            value="✅ Yes" if matched_discord_id else "➖ Was not verified",
            inline=True
        )
        embed.add_field(
            name="🎭 Role Stripped",
            value="✅ Yes" if role_removed else "➖ Not in server / no role",
            inline=True
        )
        embed.set_footer(text=f"Whitehacks 2026 | Actioned by {message.author}")
        await message.channel.send(embed=embed)

    except Exception as e:
        await client.errHandler(client, message, e)