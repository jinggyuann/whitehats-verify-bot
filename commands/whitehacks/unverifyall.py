cmd_name = "unverifyall"
import config
import discord
from database.handler import db

# Restricted to a single Discord user.
OWNER_ID            = config.OWNER_ID
PARTICIPANT_ROLE_ID = config.PARTICIPANT_ROLE_ID


class ConfirmPurgeView(discord.ui.View):
    """Owner-only confirmation before stripping the participant role en masse."""
    def __init__(self, role, members, author_str):
        super().__init__(timeout=30)
        self.role        = role
        self.members     = members
        self.author_str  = author_str
        self.message     = None

    async def _guard(self, interaction):
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message("❌ Only the command owner can confirm this.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Confirm — Remove from Everyone", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return

        # Lock the buttons and show progress while we work.
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(
            embed=discord.Embed(
                title="⏳ Removing roles…",
                description=f"Removing {self.role.mention} from {len(self.members)} member(s). This may take a moment.",
                color=discord.Color.orange()
            ),
            view=self
        )

        removed = 0
        failed  = 0
        for member in self.members:
            try:
                await member.remove_roles(self.role, reason=f"Mass purge by {self.author_str}")
                removed += 1
            except Exception:
                failed += 1

        result = discord.Embed(
            title="✅ Participant Role Purged",
            color=discord.Color.green()
        )
        result.add_field(name="Removed", value=f"`{removed}`", inline=True)
        result.add_field(name="Failed",  value=f"`{failed}`",  inline=True)
        result.set_footer(text=f"Actioned by {self.author_str} | Verification records in the database were left untouched")
        await interaction.message.edit(embed=result, view=None)
        print(f"[PURGE ROLES] {self.author_str} removed participant role from {removed} member(s), {failed} failed.")

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        await interaction.response.edit_message(
            embed=discord.Embed(title="Cancelled", description="No roles were removed.", color=discord.Color.greyple()),
            view=None
        )

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except Exception:
                pass


async def execute(client, message, args):
    try:
        if message.author.id != OWNER_ID:
            return await message.channel.send("❌ This command is restricted to the bot owner.", delete_after=5)

        role = message.guild.get_role(PARTICIPANT_ROLE_ID)
        if not role:
            return await message.channel.send("❌ Participant role not found in this server.")

        members = list(role.members)
        if not members:
            return await message.channel.send("ℹ️ No members currently have the participant role.")

        view  = ConfirmPurgeView(role, members, str(message.author))
        embed = discord.Embed(
            title="⚠️ Confirm Mass Role Removal",
            description=(
                f"This will remove {role.mention} from **{len(members)}** member(s).\n"
                "This cannot be undone automatically — everyone would need to re-verify.\n\n"
                "Press **Confirm** to proceed."
            ),
            color=discord.Color.red()
        )
        msg = await message.channel.send(embed=embed, view=view)
        view.message = msg

    except Exception as e:
        await client.errHandler(client, message, e)
