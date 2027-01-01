cmd_name = "info"
import config
import re
import discord
from functions import permissionCheck
from database.handler import db

DB_PREFIX        = "Whitehacks2026"
EXCO_ROLE_ID     = config.EXCO_ROLE_ID
DIRECTOR_ROLE_ID = config.DIRECTOR_ROLE_ID


# =========================================================================
#  NULL-SAFE HELPERS
#  The CSV-sourced data can now store None for blank fields (e.g. a missing
#  email / discord). These helpers keep the old display logic working
#  instead of crashing on `None.strip()`.
# =========================================================================
def text(p, key, default=""):
    """Return a participant field as a string, mapping None -> default."""
    v = p.get(key)
    if v is None:
        return default
    return str(v)


def make_key(p):
    """Stable identity key — must match the one used by .inject."""
    name = (p.get("Full Name") or "").strip().lower()
    team = (p.get("Team Name") or "").strip().lower()
    return f"{name}|{team}"


def is_valid_email(value):
    return bool(re.match(r"^[\w\.-]+@[\w\.-]+\.\w+$", str(value or "").strip()))


def digits_only(value):
    return re.sub(r"[\s\-()+]", "", str(value or ""))


def is_phone_query(q):
    d = digits_only(q)
    return d.isdigit() and len(d) >= 7


# =========================================================================
#  FILL-IN MODAL + DETAIL VIEW (admin tool to patch blank fields)
# =========================================================================
class FillFieldModal(discord.ui.Modal):
    def __init__(self, parent_view, field, label, validator=None):
        super().__init__(title=f"Add {label}")
        self.parent_view = parent_view
        self.field       = field
        self.validator   = validator
        self.value_input = discord.ui.TextInput(
            label=label, required=True, max_length=200,
            placeholder=f"Enter the {label.lower()}"
        )
        self.add_item(self.value_input)

    async def on_submit(self, interaction: discord.Interaction):
        value = self.value_input.value.strip()
        if self.validator and not self.validator(value):
            return await interaction.response.send_message(
                f"❌ That doesn't look like a valid {self.field.lower()}.", ephemeral=True
            )

        if not self.parent_view.update_field(self.field, value):
            return await interaction.response.send_message(
                "❌ Could not locate this participant in the database (it may have been edited).",
                ephemeral=True
            )

        self.parent_view.rebuild()
        await interaction.response.edit_message(
            embed=self.parent_view.build_detail_embed(), view=self.parent_view
        )


class HandoverSelect(discord.ui.UserSelect):
    def __init__(self, parent_view):
        super().__init__(
            placeholder="Select the member who may edit this participant's info",
            min_values=1, max_values=1
        )
        self.parent_view = parent_view

    async def callback(self, interaction: discord.Interaction):
        member = self.values[0]
        self.parent_view.designated_user_id = member.id
        self.parent_view.rebuild()
        await self.parent_view.refresh_message()
        await interaction.response.edit_message(
            content=f"✅ {member.mention} can now fill in this participant's missing info.",
            view=None
        )


class HandoverView(discord.ui.View):
    def __init__(self, parent_view):
        super().__init__(timeout=120)
        self.add_item(HandoverSelect(parent_view))


class ParticipantDetailView(discord.ui.View):
    """
    Detail embed for one participant. When Email/Discord are blank it shows
    'Add ...' buttons. Pressable by the admin who ran .info OR the designated
    member. Admin-only 'Hand to User' / 'Remove User Edit' controls let the
    admin grant or revoke the member's edit access at any time.
    """
    def __init__(self, client, participant, admin_id, designated_user_id, guild, author_str, timeout=900):
        super().__init__(timeout=timeout)
        self.client             = client
        self.participant        = participant
        self.key                = make_key(participant)
        self.admin_id           = admin_id
        self.designated_user_id = designated_user_id
        self.guild              = guild
        self.author_str         = author_str
        self.message            = None
        self.rebuild()

    # --- permissions ---
    def _can_edit(self, interaction):
        return interaction.user.id in (self.admin_id, self.designated_user_id)

    def _is_admin(self, interaction):
        return interaction.user.id == self.admin_id

    # --- state ---
    def missing_fields(self):
        missing = []
        if not text(self.participant, "Email").strip():
            missing.append(("Email", "Email Address", is_valid_email))
        if not text(self.participant, "Discord").strip():
            missing.append(("Discord", "Discord Username", None))
        return missing

    def update_field(self, field, value):
        participants = db.get(f"{DB_PREFIX}.participants") or []
        for p in participants:
            if make_key(p) == self.key:
                p[field] = value
                self.participant = p
                db.set(f"{DB_PREFIX}.participants", participants)
                return True
        return False

    def rebuild(self):
        self.clear_items()
        missing = self.missing_fields()

        for field, label, validator in missing:
            btn = discord.ui.Button(
                label=f"Add {label}", style=discord.ButtonStyle.success,
                emoji="📧" if field == "Email" else "💬"
            )
            btn.callback = self._make_fill_callback(field, label, validator)
            self.add_item(btn)

        if missing:
            if self.designated_user_id:
                rb = discord.ui.Button(label="Remove User Edit", style=discord.ButtonStyle.danger, emoji="🚫")
                rb.callback = self._remove_user
                self.add_item(rb)
            else:
                hb = discord.ui.Button(label="Hand to User", style=discord.ButtonStyle.secondary, emoji="🤝")
                hb.callback = self._hand_to_user
                self.add_item(hb)

    # --- button callbacks ---
    def _make_fill_callback(self, field, label, validator):
        async def cb(interaction: discord.Interaction):
            if not self._can_edit(interaction):
                return await interaction.response.send_message(
                    "❌ You don't have permission to edit this participant.", ephemeral=True
                )
            await interaction.response.send_modal(FillFieldModal(self, field, label, validator))
        return cb

    async def _hand_to_user(self, interaction: discord.Interaction):
        if not self._is_admin(interaction):
            return await interaction.response.send_message(
                "❌ Only the admin who ran this command can hand over editing.", ephemeral=True
            )
        await interaction.response.send_message(
            "Pick the member who should be allowed to fill in the blanks:",
            view=HandoverView(self), ephemeral=True
        )

    async def _remove_user(self, interaction: discord.Interaction):
        if not self._is_admin(interaction):
            return await interaction.response.send_message(
                "❌ Only the admin who ran this command can change edit access.", ephemeral=True
            )
        self.designated_user_id = None
        self.rebuild()
        await interaction.response.edit_message(embed=self.build_detail_embed(), view=self)

    async def refresh_message(self):
        if self.message:
            await self.message.edit(embed=self.build_detail_embed(), view=self)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except Exception:
                pass

    # --- embed ---
    def build_detail_embed(self):
        participant  = self.participant
        participants = db.get(f"{DB_PREFIX}.participants") or []
        all_keys     = db.get(f"{DB_PREFIX}.identities") or {}

        p_email = text(participant, "Email").strip().lower()
        verified_identity = None
        if p_email:
            for discord_id, identity in all_keys.items():
                if identity.get("email", "").lower() == p_email:
                    verified_identity = {"discord_id": discord_id, **identity}
                    break

        team_name = text(participant, "Team Name", "N/A")
        if team_name and team_name != "N/A":
            team_members = [
                text(p, "Full Name", "Unknown")
                for p in participants
                if text(p, "Team Name").strip() == team_name and make_key(p) != self.key
            ]
            roster_str = "\n".join(f"`{i}. {m}`" for i, m in enumerate(team_members, start=1)) \
                if team_members else "`Solo / No other members`"
        else:
            roster_str = "`N/A`"

        if verified_identity:
            verified_str = f"✅ Verified (<@{verified_identity.get('discord_id', 'Unknown')}>)"
        else:
            verified_str = "❌ Not Yet Verified"

        embed = discord.Embed(
            title=f"👤 {text(participant, 'Full Name', 'Unknown')}",
            description=f"📧 `{text(participant, 'Email', 'N/A')}`",
            color=discord.Color.green() if verified_identity else discord.Color.orange()
        )
        embed.add_field(name="🏷️ Team",          value=f"`{team_name}`",                            inline=True)
        embed.add_field(name="🏫 School",         value=f"`{text(participant, 'School', 'N/A')}`",    inline=True)
        embed.add_field(name="📱 Telegram",       value=f"`{text(participant, 'Telegram', 'N/A')}`",  inline=True)
        embed.add_field(name="📞 Phone",          value=f"`{text(participant, 'Phone', 'N/A')}`",     inline=True)
        embed.add_field(name="💬 Discord:",       value=f"`{text(participant, 'Discord', 'N/A')}`",   inline=True)
        embed.add_field(name="🔐 Discord Status", value=verified_str,                                inline=True)

        remarks = text(participant, "Remarks").strip()
        if remarks:
            embed.add_field(name="📝 Remarks", value=f"`{remarks}`", inline=False)

        embed.add_field(name="👥 Team Roster",    value=roster_str,                                  inline=False)

        # Edit-access note (controls only — participant info above is unchanged).
        missing = [label for _, label, _ in self.missing_fields()]
        if missing:
            editor = f"<@{self.designated_user_id}>" if self.designated_user_id else "admin only"
            embed.add_field(
                name="Missing Info",
                value=f"Needs: **{', '.join(missing)}**\nEditable by: {editor}",
                inline=False
            )

        embed.set_footer(text=f"Whitehacks 2026 | Queried by {self.author_str}")
        if self.guild and self.guild.icon:
            embed.set_thumbnail(url=self.guild.icon.url)
        return embed


# =========================================================================
#  PAGINATION VIEW (list of participants)
# =========================================================================
class PaginationView(discord.ui.View):
    def __init__(self, chunks, author_id, total, title="📋 Registered Participants"):
        super().__init__(timeout=120)
        self.chunks    = chunks
        self.author_id = author_id
        self.total     = total
        self.title     = title
        self.page      = 0
        self._update_buttons()

    def _update_buttons(self):
        self.first_btn.disabled = self.page == 0
        self.prev_btn.disabled  = self.page == 0
        self.next_btn.disabled  = self.page == len(self.chunks) - 1
        self.last_btn.disabled  = self.page == len(self.chunks) - 1

    def build_embed(self):
        embed = discord.Embed(
            title=f"{self.title} ({self.total} total)",
            description="\n".join(self.chunks[self.page]),
            color=discord.Color.blurple()
        )
        embed.set_footer(text=f"Page {self.page + 1} / {len(self.chunks)} | Use .info <email>/<team>/<school>/<handle> for details")
        return embed

    async def _check(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("❌ Only the person who ran this command can navigate.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="<<", style=discord.ButtonStyle.secondary, custom_id="page_first")
    async def first_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._check(interaction): return
        self.timeout = 120
        self.page = 0
        self._update_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="<", style=discord.ButtonStyle.secondary, custom_id="page_prev")
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._check(interaction): return
        self.timeout = 120
        self.page = max(0, self.page - 1)
        self._update_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label=">", style=discord.ButtonStyle.secondary, custom_id="page_next")
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._check(interaction): return
        self.timeout = 120
        self.page = min(len(self.chunks) - 1, self.page + 1)
        self._update_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label=">>", style=discord.ButtonStyle.secondary, custom_id="page_last")
    async def last_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._check(interaction): return
        self.timeout = 120
        self.page = len(self.chunks) - 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True


# =========================================================================
#  SHARED SENDERS
# =========================================================================
def _list_entry(i, p):
    return f"`{i:03}.` **{text(p, 'Full Name', 'N/A')}** — `{text(p, 'Email', 'N/A')}` | Team: `{text(p, 'Team Name', 'N/A')}`"


async def send_list(message, people, title):
    sorted_people = sorted(people, key=lambda p: text(p, "Full Name").strip().lower())
    entries = [_list_entry(i, p) for i, p in enumerate(sorted_people, start=1)]
    chunks  = [entries[i:i + 20] for i in range(0, len(entries), 20)]
    view    = PaginationView(chunks, author_id=message.author.id, total=len(people), title=title)
    await message.channel.send(embed=view.build_embed(), view=view)


async def send_participant(message, client, participant, designated_id):
    view  = ParticipantDetailView(
        client, participant, message.author.id, designated_id, message.guild, str(message.author)
    )
    embed = view.build_detail_embed()
    if view.children:
        msg = await message.channel.send(embed=embed, view=view)
        view.message = msg
    else:
        await message.channel.send(embed=embed)


async def send_team(message, participants, team_name):
    members = [p for p in participants if text(p, "Team Name").strip().lower() == team_name.strip().lower()]

    all_identities  = db.get(f"{DB_PREFIX}.identities") or {}
    verified_emails = {
        identity.get("email", "").lower(): discord_id
        for discord_id, identity in all_identities.items()
    }
    verified_count = sum(1 for p in members if text(p, "Email").lower() in verified_emails)

    member_fields = []
    for i, p in enumerate(members, start=1):
        p_email     = text(p, "Email").lower()
        is_verified = p_email in verified_emails and p_email != ""
        status_icon = "✅ Verified" if is_verified else "❌ Unverified"
        mention     = f"<@{verified_emails[p_email]}>" if is_verified else "Not Verified"

        detail_lines = [
            f"📧 `{text(p, 'Email', 'N/A')}`",
            f"💬 Discord: {mention}",
            f"🏫 School: `{text(p, 'School', 'N/A')}`",
            f"📱 Telegram: `{text(p, 'Telegram', 'N/A')}` | 📞 `{text(p, 'Phone', 'N/A')}`",
        ]
        remarks = text(p, "Remarks").strip()
        if remarks:
            detail_lines.append(f"📝 Remarks: `{remarks}`")

        body = "\n".join(
            f"{'┗' if idx == len(detail_lines) - 1 else '┣'} {ln}"
            for idx, ln in enumerate(detail_lines)
        )
        member_fields.append(f"**{i}. {text(p, 'Full Name', 'Unknown')}** {status_icon}\n{body}")

    actual_team_name = text(members[0], "Team Name", team_name)
    embed = discord.Embed(
        title=f"🏷️ Team: {actual_team_name}",
        description="\n\n".join(member_fields),
        color=discord.Color.blurple()
    )
    embed.add_field(name="👥 Total Members", value=f"`{len(members)}`",                  inline=True)
    embed.add_field(name="✅ Verified",      value=f"`{verified_count}`",                 inline=True)
    embed.add_field(name="⏳ Pending",       value=f"`{len(members) - verified_count}`",  inline=True)
    embed.set_footer(text=f"Whitehacks 2026 | Queried by {message.author}")
    if message.guild and message.guild.icon:
        embed.set_thumbnail(url=message.guild.icon.url)
    await message.channel.send(embed=embed)


def usage_embed():
    embed = discord.Embed(
        title="🔎 `.info` — how to find a participant",
        description=(
            "**List & filters**\n"
            "`.info` — list every registered participant\n"
            "`.info --verified` / `.info --unverified` — filter by verification\n\n"
            "**Find a person**\n"
            "`.info <email>` — by email address\n"
            "`.info <phone number>` — by phone number\n"
            "`.info <telegram handle>` — by Telegram handle\n"
            "`.info <discord username>` — by Discord username\n"
            "`.info @member` — by Discord mention (ping)\n\n"
            "**Find a group**\n"
            "`.info <team name>` — view a whole team\n"
            "`.info <school>` — list everyone from a school\n\n"
            "**Filling in blanks**\n"
            "If a participant is missing their email/discord, **Add** buttons appear.\n"
            "`.info <query> @member` — find them **and** let `@member` fill their own blanks.\n"
            "Use **Hand to User** / **Remove User Edit** on the result to change who can edit."
        ),
        color=discord.Color.teal()
    )
    return embed


# =========================================================================
#  COMMAND ENTRYPOINT
# =========================================================================
async def execute(client, message, args):
    try:
        # --- permission: Administrators, Exco, or Directors only ---
        author_role_ids = [role.id for role in message.author.roles]
        is_authorised   = (
            permissionCheck(message, 'administrator') or
            EXCO_ROLE_ID     in author_role_ids or
            DIRECTOR_ROLE_ID in author_role_ids
        )
        if not is_authorised:
            return await message.channel.send("❌ Permission denied. Administrators, Exco, or Directors only.", delete_after=5)

        participants = db.get(f"{DB_PREFIX}.participants") or []

        # --- separate mentions from textual args ---
        mentioned = message.mentions[0] if message.mentions else None
        text_args = [a for a in args if not re.fullmatch(r"<@!?\d+>", a)]

        # --- help ---
        if text_args and text_args[0].lower() in ("help", "--help", "-h", "?"):
            return await message.channel.send(embed=usage_embed())

        # --- verified / unverified filter ---
        if text_args and text_args[0].lower() in ("--verified", "--unverified"):
            flag = text_args[0].lower()
            if not participants:
                return await message.channel.send("📭 No participants found in the database.")

            verified_emails = {
                identity.get("email", "").lower()
                for identity in (db.get(f"{DB_PREFIX}.identities") or {}).values()
            }
            if flag == "--verified":
                filtered = [p for p in participants if text(p, "Email").strip().lower() in verified_emails and text(p, "Email").strip()]
                title    = "✅ Verified Participants"
                empty    = "📭 No verified participants yet."
            else:
                filtered = [p for p in participants if text(p, "Email").strip().lower() not in verified_emails or not text(p, "Email").strip()]
                title    = "⏳ Unverified Participants"
                empty    = "🎉 All participants are verified!"

            if not filtered:
                return await message.channel.send(empty)
            return await send_list(message, filtered, title)

        # --- no query: list everyone ---
        if not text_args and not mentioned:
            if not participants:
                return await message.channel.send("📭 No participants found in the database.")
            return await send_list(message, participants, "📋 Registered Participants")

        designated_id = mentioned.id if mentioned else None

        # =====================================================================
        #  SEARCH ROUTING (auto-detect)
        # =====================================================================

        # A) Mention only -> find by that member's Discord username; they become
        #    the default editor for any blanks.
        if not text_args and mentioned:
            uname = mentioned.name.lower()
            hits  = [p for p in participants if text(p, "Discord").strip().lower() == uname]
            if not hits:
                return await message.channel.send(embed=discord.Embed(
                    title="❌ Participant Not Found",
                    description=f"No participant has the Discord username `{uname}` ({mentioned.mention}).",
                    color=discord.Color.red()
                ))
            if len(hits) == 1:
                return await send_participant(message, client, hits[0], designated_id)
            return await send_list(message, hits, f"Matches for {mentioned.mention}")

        # Join all non-mention words so multi-word team names / schools / names
        # (e.g. "tung tung tung") are searched in full, not just the first word.
        query = " ".join(text_args).strip()

        # B) Email
        if "@" in query:
            q = query.lower()
            hits = [p for p in participants if text(p, "Email").strip().lower() == q]
            if not hits:
                return await message.channel.send(embed=discord.Embed(
                    title="❌ Participant Not Found",
                    description=f"No participant found with email `{q}`.",
                    color=discord.Color.red()
                ))
            if len(hits) == 1:
                return await send_participant(message, client, hits[0], designated_id)
            return await send_list(message, hits, f"Entries sharing `{q}`")

        # C) Phone
        if is_phone_query(query):
            q = digits_only(query)
            hits = [p for p in participants if digits_only(text(p, "Phone")) == q]
            if not hits:
                return await message.channel.send(embed=discord.Embed(
                    title="❌ Participant Not Found",
                    description=f"No participant found with phone number `{query}`.",
                    color=discord.Color.red()
                ))
            if len(hits) == 1:
                return await send_participant(message, client, hits[0], designated_id)
            return await send_list(message, hits, f"Entries with phone `{query}`")

        # D) Exact team name -> team view
        q = query.lower()
        if any(text(p, "Team Name").strip().lower() == q for p in participants):
            return await send_team(message, participants, query)

        # E) School / Telegram / Discord / name-contains
        school_hits   = [p for p in participants if text(p, "School").strip().lower() == q]
        if school_hits:
            return await send_list(message, school_hits, f"School: {query}")

        hits = [
            p for p in participants
            if text(p, "Telegram").strip().lower() == q
            or text(p, "Discord").strip().lower() == q
            or q in text(p, "Full Name").strip().lower()
        ]
        if not hits:
            return await message.channel.send(embed=discord.Embed(
                title="❌ No Match",
                description=(
                    f"Nothing matched `{query}`.\n"
                    "Try an email, phone number, team name, school, Telegram/Discord handle, "
                    "or `@mention`. Run `.info help` to see all options."
                ),
                color=discord.Color.red()
            ))
        if len(hits) == 1:
            return await send_participant(message, client, hits[0], designated_id)
        return await send_list(message, hits, f"Matches for `{query}`")

    except Exception as e:
        await client.errHandler(client, message, e)
