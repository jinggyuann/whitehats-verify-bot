import config
import discord
from datetime import datetime, timedelta
import random
import secrets
import string
import time
import re
from database.handler import db
from functions import send_verification_email

# --- CONFIGURATION ---
WHITEHACKS_GUILD_ID = config.WHITEHACKS_GUILD_ID
PARTICIPANT_ROLE_ID = config.PARTICIPANT_ROLE_ID
DB_PREFIX = "Whitehacks2026"

def redact_name(name):
    """Redacts a name, showing only the first 3 characters."""
    if not name:
        return "N/A"
    clean_name = name.strip()
    if len(clean_name) <= 3:
        return clean_name + "***"
    return clean_name[:3] + "*" * (len(clean_name) - 3)

# --- LEGACY CONFIG (For Fallback) ---
LEGACY_VERIFIED_ROLE_ID = config.LEGACY_VERIFIED_ROLE_ID

def setup(client):
    @client.event
    async def on_interaction(interaction: discord.Interaction):
        if interaction.type != discord.InteractionType.component:
            return

        cid = interaction.data.get("custom_id")
        user = interaction.user
        
        # =========================================================================
        #  ROUTING LOGIC: WHITEHACKS 2026 vs LEGACY
        # =========================================================================
        
        if interaction.guild and interaction.guild.id == WHITEHACKS_GUILD_ID:
            await handle_whitehacks_logic(client, interaction, cid)
        else:
            await handle_legacy_logic(client, interaction, cid)


    # =========================================================================
    #  NEW IMPLEMENTATION: WHITEHACKS 2026
    # =========================================================================
    async def handle_whitehacks_logic(client, interaction: discord.Interaction, cid: str):
        import asyncio
        
        # --- CONFIGURATION CONSTANTS ---
        EXCO_ROLE_ID = config.EXCO_ROLE_ID
        DIRECTOR_ROLE_ID = config.DIRECTOR_ROLE_ID
        SUPPORT_CATEGORY_ID = config.SUPPORT_CATEGORY_ID
        ARCHIVE_CATEGORY_ID = config.ARCHIVE_CATEGORY_ID
        GENERAL_SUPPORT_CATEGORY_ID = config.GENERAL_SUPPORT_CATEGORY_ID
        
        participant_role = interaction.guild.get_role(PARTICIPANT_ROLE_ID)
        exco_role = interaction.guild.get_role(EXCO_ROLE_ID)
        director_role = interaction.guild.get_role(DIRECTOR_ROLE_ID)

        print(f"[WHITEHACKS INT] {interaction.user} triggered {cid}")
        
        # --- Helpers ---
        def is_valid_name(name: str):
            return re.match(r"^[^\W\d_][\w\s\-\'\(\)\/\.,·]{3,50}$", name) is not None

        def is_valid_email(email: str):
            return re.match(r"(^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$)", email) is not None

        async def get_control_panel_message(channel):
            """Scans chat history to find the bot's Control Panel message to edit buttons."""
            async for msg in channel.history(limit=10, oldest_first=True):
                if msg.author == client.user and msg.embeds and "Ticket #" in (msg.embeds[0].title or ""):
                    return msg
            return None

        # --- LOGIC START ---

        # 1. VERIFY BUTTON
        if cid == "verify":
            if db.get(f"{DB_PREFIX}.{interaction.user.id}.verified") and (participant_role in interaction.user.roles):
                return await interaction.response.send_message("```yaml\nYou are already verified. No further action is needed.\n```", ephemeral=True)

            cooldown_key = f"{DB_PREFIX}.{interaction.user.id}.email_cooldown"
            if db.get(cooldown_key) and (db.get(cooldown_key) - time.time() > 0):
                remaining = int(db.get(cooldown_key) - time.time())
                return await interaction.response.send_message(f"```yaml\nA verification email was sent recently. Please wait {remaining}s before requesting another.\n```", ephemeral=True)

            class DataCollectionModal(discord.ui.Modal, title="Whitehacks Verification"):
                name_input = discord.ui.TextInput(label="Registered Name", placeholder="Enter full name", min_length=3, max_length=50, required=True)
                email_input = discord.ui.TextInput(label="Registered Email", placeholder="Enter associated email", required=True)

                async def on_submit(self, modal_interaction: discord.Interaction):
                    fullname_input = self.name_input.value.strip().lower()
                    email_input = self.email_input.value.strip().lower()
                    discord_username = modal_interaction.user.name.lower()


                    if not is_valid_name(fullname_input):
                        return await modal_interaction.response.send_message("```diff\n- The name entered doesn't look valid. Please use your full name as registered.\n```", ephemeral=True)
                    if not is_valid_email(email_input):
                        return await modal_interaction.response.send_message("```diff\n- The email entered doesn't look valid. Please check it and try again.\n```", ephemeral=True)

                    participants = db.get(f"{DB_PREFIX}.participants") or []
                    matched_user = None
                    for p in participants:
                        p_name = (p.get("Full Name") or "").strip().lower()
                        p_email = (p.get("Email") or "").strip().lower()
                        p_discord = (p.get("Discord") or "").strip().lower()

                        
                        # Require exact match across Name, Email, and Discord Username
                        if p_name == fullname_input and p_email == email_input and p_discord == discord_username:
                            matched_user = p
                            break

                    if not matched_user:
                        error_msg = (
                            "```diff\n"
                            "Verification unsuccessful\n\n"
                            "We couldn't find a registration matching those details. Please make sure your "
                            "name and email exactly match what you submitted on the registration form, and that "
                            "you're signed in to the Discord account you registered with.\n\n"
                            "If you're still having trouble, please open a support ticket and our team will be happy to help.\n"
                            "```"
                        )
                        return await modal_interaction.response.send_message(error_msg, ephemeral=True)

                    await modal_interaction.response.defer(ephemeral=True)
                    
                    try:
                        code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))
                        expiry = time.time() + 600
                        
                        real_fullname = matched_user.get("Full Name", self.name_input.value.strip())
                        real_email = matched_user.get("Email", self.email_input.value.strip())
                        
                        send_verification_email(real_email, real_fullname, code, is_whitehacks=True)

                        db.set(f"{DB_PREFIX}.{interaction.user.id}.temp_code", code)
                        db.set(f"{DB_PREFIX}.{interaction.user.id}.temp_expiry", expiry)
                        db.set(f"{DB_PREFIX}.{interaction.user.id}.temp_name", real_fullname)
                        db.set(f"{DB_PREFIX}.{interaction.user.id}.temp_email", real_email)
                        db.set(cooldown_key, time.time() + 60)

                        embed = discord.Embed(
                            title="Verification Email Sent",
                            description=f"A verification code has been sent to **{real_email}**.",
                            color=0x2b2d31,
                            timestamp=datetime.utcnow()
                        )
                        embed.add_field(
                            name="Next Step",
                            value="Enter the 6-character code below within **10 minutes**. After that it will expire and you'll need to request a new one.",
                            inline=False
                        )
                        embed.set_footer(
                            text="Need help verifying? Use the Get Support button in the panel above."
                        )
                        
                        view = discord.ui.View(timeout=None)
                        view.add_item(discord.ui.Button(label="Enter Code", style=discord.ButtonStyle.primary, custom_id="verify_input_code"))
                        
                        await modal_interaction.followup.send(embed=embed, view=view, ephemeral=True)
                        
                    except Exception as e:
                        await modal_interaction.followup.send("```diff\n- We couldn't send the verification email. Please try again shortly, or open a support ticket if the problem continues.\n```", ephemeral=True)

            await interaction.response.send_modal(DataCollectionModal())


        # 2. CODE INPUT
        elif cid == "verify_input_code":
            class CodeInputModal(discord.ui.Modal, title="Enter Verification Code"):
                code_input = discord.ui.TextInput(
                    label="6-Character Code",
                    placeholder="XXXXXX",
                    min_length=6,
                    max_length=6,
                    required=True
                )

                async def on_submit(self, modal_interaction: discord.Interaction):
                    input_code = self.code_input.value.strip().upper()

                    saved_code = db.get(f"{DB_PREFIX}.{interaction.user.id}.temp_code")
                    expiry    = db.get(f"{DB_PREFIX}.{interaction.user.id}.temp_expiry")

                    if not saved_code:
                        return await modal_interaction.response.send_message(
                            "```diff\n- Your verification session has expired. Please start again by clicking Verify.\n```", ephemeral=True
                        )
                    if time.time() > expiry:
                        return await modal_interaction.response.send_message(
                            "```diff\n- Your verification code has expired. Please request a new one.\n```", ephemeral=True
                        )

                    if input_code == saved_code:
                        # 1. Assign role
                        role = modal_interaction.guild.get_role(PARTICIPANT_ROLE_ID)
                        if role:
                            await modal_interaction.user.add_roles(role)
                        
                        # 2. Retrieve temp data
                        real_name  = db.get(f"{DB_PREFIX}.{interaction.user.id}.temp_name")
                        real_email = db.get(f"{DB_PREFIX}.{interaction.user.id}.temp_email")
                        
                        # 3. Persist verified state
                        db.set(f"{DB_PREFIX}.{interaction.user.id}.verified", True)
                        db.set(f"{DB_PREFIX}.identities.{interaction.user.id}", {
                            "name": real_name, 
                            "email": real_email
                        })
                        
                        # 4. Cleanup ALL temp keys  ← BUG FIX #5
                        db.delete(f"{DB_PREFIX}.{interaction.user.id}.temp_code")
                        db.delete(f"{DB_PREFIX}.{interaction.user.id}.temp_expiry")
                        db.delete(f"{DB_PREFIX}.{interaction.user.id}.temp_name")
                        db.delete(f"{DB_PREFIX}.{interaction.user.id}.temp_email")

                        # 5. Fetch team data  ← BUG FIX #2 (load_participants replaced)
                        participants = db.get(f"{DB_PREFIX}.participants") or []
                        
                        current_user = next(
                            (p for p in participants if (p.get("Email") or "").lower() == real_email.lower()), {}
                        )
                        
                        team_name = current_user.get("Team Name") or "N/A"
                        school    = current_user.get("School") or "N/A"

                        team_members = [
                            p for p in participants 
                            if p.get("Team Name") == team_name 
                            and team_name != "N/A"
                            and (p.get("Email") or "").lower() != real_email.lower()
                        ]
                        
                        redacted_roster = ", ".join([
                            f"`{redact_name(m.get('Full Name', ''))}`" for m in team_members
                        ])
                        if not redacted_roster:
                            redacted_roster = "`No other team members.`"

                        # 6. Build and SEND success embed  ← BUG FIX #3
                        embed = discord.Embed(
                            title="Verification Complete",
                            description=(
                                f"Welcome to Whitehacks 2026, **{real_name}**.\n"
                                "SMU Whitehats wishes you the best of luck for Whitehacks 2026!"
                            ),
                            color=0x39FF14
                        )
                        embed.add_field(name="Team",         value=f"`{team_name}`",    inline=True)
                        embed.add_field(name="School",       value=f"`{school}`",       inline=True)
                        embed.add_field(name="Squad Roster", value=redacted_roster,     inline=False)
                        embed.set_footer(text="SMU Whitehats")

                        await modal_interaction.response.send_message(embed=embed, ephemeral=True)  # ← THE FIX
                        print(f"[VERIFIED] {interaction.user} verified as {real_name} ({real_email})")

                    else:
                        # ← BUG FIX #4: Handle wrong code
                        await modal_interaction.response.send_message(
                            "```diff\n- That code is incorrect. Please check it and try again.\n```", ephemeral=True
                        )
            await interaction.response.send_modal(CodeInputModal())

        # 3. SUPPORT REQUEST
        elif cid == "verify_support":
            if db.get(f"{DB_PREFIX}.{interaction.user.id}.verified") and (participant_role in interaction.user.roles):
                return await interaction.response.send_message("🚫 You are already verified.", ephemeral=True)

            active_ticket = db.get(f"{DB_PREFIX}.{interaction.user.id}.active_ticket")
            if active_ticket:
                ch = interaction.guild.get_channel(active_ticket)
                if ch: return await interaction.response.send_message(f"⚠️ You have an open ticket: {ch.mention}", ephemeral=True)
                else: db.delete(f"{DB_PREFIX}.{interaction.user.id}.active_ticket")

            class SupportModal(discord.ui.Modal, title="Open Support Ticket"):
                issue = discord.ui.TextInput(label="Describe Issue", style=discord.TextStyle.paragraph, required=True, placeholder="I cannot verify because...")
                async def on_submit(self, modal_interaction: discord.Interaction):
                    await modal_interaction.response.defer(ephemeral=True)
                    try:
                        t_count = (db.get(f"{DB_PREFIX}.ticket_count") or 0) + 1
                        db.set(f"{DB_PREFIX}.ticket_count", t_count)
                        
                        cat = modal_interaction.guild.get_channel(SUPPORT_CATEGORY_ID)
                        overwrites = {
                            modal_interaction.guild.default_role: discord.PermissionOverwrite(read_messages=False),
                            modal_interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
                            exco_role: discord.PermissionOverwrite(read_messages=True, send_messages=True),
                            director_role: discord.PermissionOverwrite(read_messages=True, send_messages=True)
                        }
                        
                        ch = await modal_interaction.guild.create_text_channel(f"verify-{t_count:04d}", category=cat, overwrites=overwrites)
                        db.set(f"{DB_PREFIX}.{interaction.user.id}.active_ticket", ch.id)

                        embed = discord.Embed(title=f"Verify Ticket #{t_count:04d}", description=f"**User:** {modal_interaction.user.mention}\n**Issue:** {self.issue.value}", color=discord.Color.orange())
                        embed.set_footer(text="Staff Control Panel")
                        
                        view = discord.ui.View(timeout=None)
                        view.add_item(discord.ui.Button(label="Close Ticket", style=discord.ButtonStyle.red, custom_id="ticket_close", emoji="🔒"))
                        view.add_item(discord.ui.Button(label="Archive", style=discord.ButtonStyle.primary, custom_id="ticket_archive", emoji="🗄️"))
                        view.add_item(discord.ui.Button(label="Escalate", style=discord.ButtonStyle.secondary, custom_id="ticket_escalate", emoji="📢")) # Grey Button

                        await ch.send(f"{modal_interaction.user.mention} {exco_role.mention}", embed=embed, view=view)
                        await ch.send(f"Hi there {modal_interaction.user.mention}!\n\nPlease do describe your issue in further detail here. This will ensure that we are able to help you in the best way possible!")
                        await modal_interaction.followup.send(f"✅ Ticket created: {ch.mention}", ephemeral=True)
                    except Exception as e:
                        await modal_interaction.followup.send("❌ Error creating ticket.", ephemeral=True)
            
            await interaction.response.send_modal(SupportModal())

        # 4. TICKET: ESCALATE (Grey Button)
        elif cid == "ticket_escalate":
            if (exco_role not in interaction.user.roles) and (director_role not in interaction.user.roles):
                return await interaction.response.send_message("🚫 Staff only.", ephemeral=True)
            # Mark the ticket as escalated so a participant's close request routes
            # to Directors/Admins instead of Exco.
            db.set(f"{DB_PREFIX}.escalated.{interaction.channel_id}", True)
            await interaction.response.send_message(f"📢 **ESCALATION**\n{director_role.mention}, assistance required!", allowed_mentions=discord.AllowedMentions(roles=True))


        elif cid == "ticket_archive":
            if (exco_role not in interaction.user.roles) and (director_role not in interaction.user.roles):
                return await interaction.response.send_message("🚫 Staff only.", ephemeral=True)

            archive_cat = interaction.guild.get_channel(ARCHIVE_CATEGORY_ID)
            
            # Abort any pending deletions
            db.delete(f"{DB_PREFIX}.channel_status.{interaction.channel_id}")

            # Delete the "Warning" message if "Archive Instead" was clicked
            try:
                if interaction.message.embeds and interaction.message.embeds[0].color == discord.Color.red():
                    await interaction.message.delete()
            except:
                pass 

            # Disable buttons permanently on the Main Control Panel
            panel_msg = await get_control_panel_message(interaction.channel)
            if panel_msg:
                view = discord.ui.View.from_message(panel_msg)
                for child in view.children: child.disabled = True
                
                # Update title styling
                embed = panel_msg.embeds[0]
                if "(Closing...)" in (embed.title or ""):
                    embed.title = embed.title.replace(" (Closing...)", "")
                embed.title = f"{embed.title} (Archived)"
                embed.color = discord.Color.dark_grey()
                
                await panel_msg.edit(embed=embed, view=view)

            # Rename, Move, and Set Read-Only Permissions
            if interaction.channel.category_id != ARCHIVE_CATEGORY_ID:
                # 1. Capture users (participants) involved before syncing wipes them
                participants_to_mute = []
                for target, overwrite in interaction.channel.overwrites.items():
                    if isinstance(target, discord.Member) and not target.bot:
                        participants_to_mute.append(target)
                        # Clean DB active ticket record
                        db.delete(f"{DB_PREFIX}.{target.id}.active_ticket")

                # 2. Rename
                new_name = interaction.channel.name.replace("verify", "archive").replace("ticket", "archive")
                
                # 3. Move to Archive Category and Sync Permissions
                # This applies the Category's permissions (Staff: View/Send, Everyone: None)
                await interaction.channel.edit(category=archive_cat, name=new_name, sync_permissions=True)
                
                # 4. Re-apply permissions for participants (View: YES, Send: NO)
                for user in participants_to_mute:
                    await interaction.channel.set_permissions(
                        user, 
                        read_messages=True, 
                        send_messages=False, 
                        reason="Ticket Archived: Read Only Access"
                    )

                await interaction.response.send_message("🗄️ **Ticket Archived.** User set to Read-Only.")
            else:
                await interaction.response.send_message("⚠️ Ticket is already archived.", ephemeral=True)
        # 6. TICKET: CLOSE (Start Timer)
        elif cid == "ticket_close":
            is_staff = (
                exco_role in interaction.user.roles
                or director_role in interaction.user.roles
                or interaction.user.guild_permissions.administrator
            )

            # --- PARTICIPANT: turn the press into a close REQUEST for staff ---
            if not is_staff:
                escalated   = bool(db.get(f"{DB_PREFIX}.escalated.{interaction.channel_id}"))
                target_role = (director_role if escalated else exco_role) or exco_role or director_role

                # Light anti-spam: one request per hour per channel.
                cooldown_key = f"{DB_PREFIX}.close_request_cd.{interaction.channel_id}"
                existing_cd  = db.get(cooldown_key)
                if existing_cd and (existing_cd - time.time() > 0):
                    return await interaction.response.send_message(
                        "⏳ A close request was already sent recently. Please wait for staff to action it.",
                        ephemeral=True
                    )
                db.set(cooldown_key, time.time() + 3600)

                tier  = "Directors / Admins" if escalated else "Exco"
                embed = discord.Embed(
                    title="🔔 Ticket Close Requested",
                    description=(
                        f"{interaction.user.mention} has requested that this ticket be closed.\n"
                        f"{target_role.mention if target_role else '@staff'}, please review and close it when ready."
                    ),
                    color=discord.Color.orange()
                )
                embed.set_footer(text=f"Routed to {tier}" + (" • escalated" if escalated else ""))

                # Public request that pings staff...
                await interaction.channel.send(
                    content=(target_role.mention if target_role else None),
                    embed=embed,
                    allowed_mentions=discord.AllowedMentions(roles=True)
                )
                # ...and a private confirmation to the participant.
                return await interaction.response.send_message(
                    f"✅ Your request to close this ticket has been sent to **{tier}**. "
                    f"They'll close it shortly.",
                    ephemeral=True
                )

            # --- STAFF: existing close-with-timer flow ---
            # 1. Defer immediately (This is the INITIAL response)
            await interaction.response.defer()

            # Set Flag
            db.set(f"{DB_PREFIX}.channel_status.{interaction.channel_id}", "closing")

            # Disable Panel Buttons immediately
            if interaction.message:
                view = discord.ui.View.from_message(interaction.message)
                for child in view.children: child.disabled = True
                
                panel_embed = interaction.message.embeds[0]
                original_title = panel_embed.title or ""
                
                # Update title to show closing status (Prevent duplicates)
                if "(Closing...)" not in original_title:
                    panel_embed.title = f"{original_title} (Closing...)"
                
                await interaction.message.edit(embed=panel_embed, view=view)

            # Send Warning Panel
            confirm_embed = discord.Embed(
                description="⚠️ **Ticket will be DELETED in 60 seconds.**\nPress the **Delete Now** button to delete the ticket immediately. Press the **Archive** button to archive this ticket. Press the **Cancel** button to cancel this process.", 
                color=discord.Color.red()
            )
            
            view_conf = discord.ui.View(timeout=None)
            view_conf.add_item(discord.ui.Button(label="Delete Now", style=discord.ButtonStyle.danger, custom_id="ticket_delete_now", emoji="💣"))
            view_conf.add_item(discord.ui.Button(label="Archive Instead", style=discord.ButtonStyle.primary, custom_id="ticket_archive"))
            view_conf.add_item(discord.ui.Button(label="Cancel", style=discord.ButtonStyle.secondary, custom_id="ticket_cancel_delete"))

            # 2. FIXED: Use followup.send because we already deferred
            await interaction.followup.send(embed=confirm_embed, view=view_conf)

            # Wait 60 seconds
            await asyncio.sleep(60)

            # --- Check Flag & Category ---
            try:
                ch = interaction.guild.get_channel(interaction.channel_id)
                status = db.get(f"{DB_PREFIX}.channel_status.{interaction.channel_id}")
                
                # Delete ONLY if: Flag exists AND Channel exists AND Not Archived
                if ch and status == "closing" and ch.category_id != ARCHIVE_CATEGORY_ID:
                    for target in ch.overwrites:
                        if isinstance(target, discord.Member): db.delete(f"{DB_PREFIX}.{target.id}.active_ticket")
                    
                    db.delete(f"{DB_PREFIX}.channel_status.{interaction.channel_id}")
                    db.delete(f"{DB_PREFIX}.escalated.{interaction.channel_id}")
                    db.delete(f"{DB_PREFIX}.close_request_cd.{interaction.channel_id}")
                    await ch.delete(reason="Ticket Closed")
                
                elif ch and ch.category_id == ARCHIVE_CATEGORY_ID:
                    # Clean up flag if it was archived during the timer
                    db.delete(f"{DB_PREFIX}.channel_status.{interaction.channel_id}")
            except Exception as e:
                pass
        # 7. TICKET: CANCEL CLOSE
        elif cid == "ticket_cancel_delete":
            if (exco_role not in interaction.user.roles) and (director_role not in interaction.user.roles):
                return await interaction.response.send_message("🚫 Staff only.", ephemeral=True)
            # Remove Flag
            db.delete(f"{DB_PREFIX}.channel_status.{interaction.channel_id}")
            
            # Re-enable Panel Buttons
            panel_msg = await get_control_panel_message(interaction.channel)
            
            if panel_msg:
                # Reconstruct the fresh view
                view = discord.ui.View(timeout=None)
                view.add_item(discord.ui.Button(label="Close Ticket", style=discord.ButtonStyle.red, custom_id="ticket_close", emoji="🔒"))
                view.add_item(discord.ui.Button(label="Archive", style=discord.ButtonStyle.primary, custom_id="ticket_archive", emoji="🗄️"))
                view.add_item(discord.ui.Button(label="Escalate", style=discord.ButtonStyle.secondary, custom_id="ticket_escalate", emoji="📢"))
                
                # Restore Title (Remove "Closing...")
                embed = panel_msg.embeds[0]
                if "(Closing...)" in embed.title:
                    embed.title = embed.title.replace(" (Closing...)", "")
                
                await panel_msg.edit(embed=embed, view=view)
            else:
                print(f"[DEBUG] Could not find control panel message in {interaction.channel.name}")

            try:
                await interaction.message.delete() # Delete warning message
            except:
                pass 
            
            await interaction.response.send_message("✅ Deletion cancelled. Buttons re-enabled.", ephemeral=True)

        # 8. TICKET: DELETE NOW
        elif cid == "ticket_delete_now":
            if (exco_role not in interaction.user.roles) and (director_role not in interaction.user.roles):
                return await interaction.response.send_message("🚫 Staff only.", ephemeral=True)
            
            await interaction.response.defer()
            try:
                for target in interaction.channel.overwrites:
                    if isinstance(target, discord.Member): db.delete(f"{DB_PREFIX}.{target.id}.active_ticket")
                db.delete(f"{DB_PREFIX}.channel_status.{interaction.channel_id}")
                db.delete(f"{DB_PREFIX}.escalated.{interaction.channel_id}")
                db.delete(f"{DB_PREFIX}.close_request_cd.{interaction.channel_id}")
                await interaction.channel.delete(reason="Manual Force Delete")
            except Exception as e:
                await interaction.followup.send(f"❌ Error deleting: {e}")

        elif cid == "general_support":
            # 1. Eligibility: MUST be Verified AND have Role
            is_db_verified = db.get(f"{DB_PREFIX}.{interaction.user.id}.verified")
            has_role = participant_role in interaction.user.roles
            
            if not (is_db_verified and has_role):
                return await interaction.response.send_message(
                    "🚫 **Access Denied**\nYou must be a verified participant to use this support channel.\nIf you have issues verifying, please use the **Green Verify Button**.", 
                    ephemeral=True
                )

            # 2. Check for Active Tickets
            active_ticket = db.get(f"{DB_PREFIX}.{interaction.user.id}.active_ticket")
            if active_ticket:
                ch = interaction.guild.get_channel(active_ticket)
                if ch: 
                    return await interaction.response.send_message(f"⚠️ You already have an open ticket: {ch.mention}", ephemeral=True)
                else: 
                    db.delete(f"{DB_PREFIX}.{interaction.user.id}.active_ticket")

            await interaction.response.defer(ephemeral=True)

            try:
                # 3. Ticket Setup (Shared Counter)
                t_count = (db.get(f"{DB_PREFIX}.ticket_count") or 0) + 1
                db.set(f"{DB_PREFIX}.ticket_count", t_count)
                
                # FIXED: Changed modal_interaction -> interaction
                cat = interaction.guild.get_channel(GENERAL_SUPPORT_CATEGORY_ID)
                
                overwrites = {
                    interaction.guild.default_role: discord.PermissionOverwrite(read_messages=False),
                    interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
                    exco_role: discord.PermissionOverwrite(read_messages=True, send_messages=True),
                    director_role: discord.PermissionOverwrite(read_messages=True, send_messages=True)
                }
                
                # Name: ticket-xxxx
                ch = await interaction.guild.create_text_channel(
                    f"ticket-{t_count:04d}", 
                    category=cat, 
                    overwrites=overwrites,
                    topic=f"General Support | User: {interaction.user.id}"
                )
                
                db.set(f"{DB_PREFIX}.{interaction.user.id}.active_ticket", ch.id)

                # 4. Control Panel
                embed = discord.Embed(
                    title=f"🆘 Ticket #{t_count:04d}", 
                    description=f"**User:** {interaction.user.mention}\n**Issue:** General Support Request", 
                    color=discord.Color.blue()
                )
                embed.set_footer(text="Staff Control Panel")
                
                view = discord.ui.View(timeout=None)
                view.add_item(discord.ui.Button(label="Close Ticket", style=discord.ButtonStyle.red, custom_id="ticket_close", emoji="🔒"))
                view.add_item(discord.ui.Button(label="Archive", style=discord.ButtonStyle.primary, custom_id="ticket_archive", emoji="🗄️"))
                view.add_item(discord.ui.Button(label="Escalate", style=discord.ButtonStyle.secondary, custom_id="ticket_escalate", emoji="📢"))

                await ch.send(f"{interaction.user.mention} {exco_role.mention}", embed=embed, view=view)
                
                # 5. Follow-up Prompt
                await ch.send(f"**Hi {interaction.user.mention}!** 👋\nPlease describe your issue below so our team can assist you.")

                await interaction.followup.send(f"✅ Ticket created: {ch.mention}", ephemeral=True)

            except Exception as e:
                print(f"GenSupport Error: {e}")
                await interaction.followup.send("❌ Error creating ticket. Please contact admin.", ephemeral=True)
    
    # =========================================================================
    #  LEGACY IMPLEMENTATION (WhiteHats 2025) - DO NOT TOUCH
    # =========================================================================
    async def handle_legacy_logic(client, interaction: discord.Interaction, cid: str):
        # ... [User's Original Code copied EXACTLY below] ...
        print(f"[INTERACTION] {interaction.user} triggered {cid}")

        def DoesUserExist(interaction):
            userid = interaction.user.id
            user_in_db = db.get(f"WhiteHats2025.{userid}")

            if user_in_db is None:
                return False
            else:
                return True
            
        def IsEmailRegistered(interaction, email):
            emailLogs = db.get("WhiteHats2025.logs")

            if (emailLogs is not None) and (email in emailLogs):
                return True
            else:
                return False
            
        verifyRole = interaction.guild.get_role(LEGACY_VERIFIED_ROLE_ID)
        if db.get(f"WhiteHats2025.{interaction.user.id}.emailSendingCooldown") is None: db.set(f"WhiteHats2025.{interaction.user.id}.emailSendingCooldown", 0)
            
        if cid == "verify":
            if db.get(f"WhiteHats2025.{interaction.user.id}.emailSendingCooldown") - time.time() > 0:
                return await interaction.response.send_message(content=f"{interaction.user.mention}, you have recently submitted a request for a verification code. Please wait for a while before requesting another.", ephemeral=True)

            elif DoesUserExist(interaction) and (db.get(f"WhiteHats2025.{interaction.user.id}.email") is not None) and (not db.get(f"WhiteHats2025.{interaction.user.id}.verified")) and (verifyRole in interaction.user.roles):
                return await interaction.response.send_message(content=f"{interaction.user.mention}, You have already verified your account. Thank you for using WhiteHats support bot!", ephemeral=True)
            else:
                class EmailDataCollection(discord.ui.Modal, title="WhiteHats Verification"):
                    emailData = discord.ui.TextInput(
                        label="Please enter your SMU registered email",
                        style=discord.TextStyle.paragraph,
                        placeholder="Enter your SMU registered email here. It should end with @smu.edu.sg",
                        required=True,
                        max_length=200
                    )

                    async def on_submit(self, modal_interaction: discord.Interaction):
                        email = self.emailData.value.strip()
                        print(f"[DATA RECEIVED] {interaction.user} has provided the following data: {email}")
                        
                        if db.get(f"WhiteHats2025.{interaction.user.id}.emailSendingCooldown") - time.time() > 0:
                            return await modal_interaction.response.send_message(content=f"{interaction.user.mention}, you have recently submitted a request for a verification code. Please wait for a while before requesting another.", ephemeral=True)
                        elif IsEmailRegistered(interaction, email):
                            return await modal_interaction.response.send_message(content=f"{interaction.user.mention}, The email you have provided is already registered. Please contact WhiteHats tech team for more information.", ephemeral=True)
                        else:
                            # ******************** SUCCESS EMBED ********************
                            SuccessEmbed = discord.Embed(
                                title="Email submission successful",
                                description=f"Please check your SMU Email (`{email}`) for the verification code!",
                                color=discord.Color.green()
                            )

                            SuccessEmbed.set_footer(
                                text="Should you encounter any issues verifying, do not hesitate to contact our tech team!",
                                icon_url=interaction.guild.icon.url if interaction.guild.icon else None
                            )

                            view = discord.ui.View(timeout=None)  # persistent-ready
                            button = discord.ui.Button(
                                label="Enter verification code",
                                style=discord.ButtonStyle.primary,
                                custom_id="verify_code",  # must be set for interactions
                                disabled=False
                            )
                            view.add_item(button)

                            # ******************** FAIL EMBED ********************
                            FailEmbed = discord.Embed(
                                title="Email submission unsuccessful",
                                description=f"The email that you have provided is invalid. Please make sure the email you submit ends with `@smu.edu.sg`. For more information, please contact your administrator.",
                                color=discord.Color.red()
                            )
                            FailEmbed.set_footer(
                                text="Should you encounter any issues verifying, do not hesitate to contact our tech team!",
                                icon_url=interaction.guild.icon.url if interaction.guild.icon else None
                            )

                            # ******************** CODE GENERATOR ********************
                            def generate_code(length=6):
                                characters = string.ascii_uppercase + string.digits  # A-Z and 0-9
                                return ''.join(secrets.choice(characters) for _ in range(length))
                            
                            if email.endswith("@smu.edu.sg"):
                                await modal_interaction.response.defer(ephemeral=True)
                                try:
                                    expire_for_verify = time.time() + 600
                                    code_for_verify = generate_code()
                                    send_verification_email(email, f"{interaction.user}", code_for_verify)
                                    db.set(f"WhiteHats2025.{interaction.user.id}.emailSendingCooldown", time.time() + 60)
                                    print(f"[COOLDOWN] A 1 minute cooldown has been applied to {interaction.user}")
                                    db.set(f"WhiteHats2025.{interaction.user.id}.vcode", f"{code_for_verify}")
                                    db.set(f"WhiteHats2025.{interaction.user.id}.email", email)
                                    print(f"[INFO LOGGED] A verification code [{code_for_verify}] for {email} has been prepared. The code will expire at {expire_for_verify}")
                                    db.set(f"WhiteHats2025.{interaction.user.id}.vcode_expire", expire_for_verify)

                                    await modal_interaction.followup.send(
                                        embed=SuccessEmbed,
                                        content=f"{interaction.user.mention}",
                                        view=view,
                                        ephemeral=True
                                    )
                                    
                                except Exception as e:
                                    await client.errHandler(client, interaction, e)
                            else:
                                await modal_interaction.response.defer(ephemeral=True)
                                await modal_interaction.followup.send(
                                    embed=FailEmbed,
                                    content=f"{interaction.user.mention}",
                                    ephemeral=True
                                )

                await interaction.response.send_modal(EmailDataCollection())

        elif cid == "verify_input_code":
            # --- MODAL 2: Code Entry ---
            class CodeInputModal(discord.ui.Modal, title="Enter Verification Code"):
                code_input = discord.ui.TextInput(
                    label="6-Digit Code",
                    placeholder="XXXXXX",
                    min_length=6,
                    max_length=6,
                    required=True
                )

                async def on_submit(self, modal_interaction: discord.Interaction):
                    input_code = self.code_input.value.strip().upper()
                    user_id = str(interaction.user.id) # Ensure string key for consistency
                    
                    # Retrieve temp data
                    saved_code = db.get(f"{DB_PREFIX}.{user_id}.temp_code")
                    expiry = db.get(f"{DB_PREFIX}.{user_id}.temp_expiry")

                    # --- Validation Checks ---
                    if not saved_code:
                        return await modal_interaction.response.send_message("❌ No verification session found. Please click 'Verify' again.", ephemeral=True)
                    
                    if time.time() > expiry:
                        return await modal_interaction.response.send_message("❌ Code expired. Please request a new one.", ephemeral=True)

                    if input_code == saved_code:
                        # --- SUCCESS LOGIC ---
                        
                        # 1. Retrieve the temporary info we saved earlier
                        real_name = db.get(f"{DB_PREFIX}.{user_id}.temp_name")
                        real_email = db.get(f"{DB_PREFIX}.{user_id}.temp_email")
                        
                        # 2. Assign Role
                        role = modal_interaction.guild.get_role(PARTICIPANT_ROLE_ID)
                        if role:
                            await modal_interaction.user.add_roles(role)
                        
                        # 3. CONSOLIDATED DATABASE SAVE
                        # We save ONE object containing everything you need to know about the user.
                        user_profile = {
                            "verified": True,
                            "full_name": real_name,
                            "email": real_email,
                            "verified_at": int(time.time()),
                            "discord_name": str(interaction.user),
                            "discord_id": interaction.user.id
                        }
                        
                        # Save to main user key: Whitehacks2026.123456789
                        db.set(f"{DB_PREFIX}.{user_id}", user_profile)
                        
                        # 4. Logs (Optional: Keep a master list of emails for quick dupe checking)
                        if db.get(f"{DB_PREFIX}.logs") is None: db.set(f"{DB_PREFIX}.logs", [])
                        db.push(f"{DB_PREFIX}.logs", real_email)

                        # 5. Cleanup temp keys
                        db.delete(f"{DB_PREFIX}.{user_id}.temp_code")
                        db.delete(f"{DB_PREFIX}.{user_id}.temp_expiry")
                        db.delete(f"{DB_PREFIX}.{user_id}.temp_name")
                        db.delete(f"{DB_PREFIX}.{user_id}.temp_email")
                        
                        # 6. Response
                        embed = discord.Embed(
                            title="✅ Verified Successfully",
                            description=f"Welcome, **{real_name}**! You now have access to Whitehacks 2026.",
                            color=discord.Color.green()
                        )
                        # Optional: Add the event banner as a thumbnail
                        embed.set_thumbnail(url=interaction.guild.icon.url if interaction.guild.icon else None)
                        
                        await modal_interaction.response.send_message(embed=embed, ephemeral=True)
                        print(f"[VERIFIED] User {interaction.user} verified as {real_name} ({real_email})")
                        
                    else:
                        await modal_interaction.response.send_message("❌ Invalid Code. Please try again.", ephemeral=True)

            await interaction.response.send_modal(CodeInputModal())