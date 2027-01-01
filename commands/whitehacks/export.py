cmd_name = "export"
import config
import io
import re
import json
import discord
from database.handler import db

DB_PREFIX        = "Whitehacks2026"
EXCO_ROLE_ID     = config.EXCO_ROLE_ID
DIRECTOR_ROLE_ID = config.DIRECTOR_ROLE_ID


# --- null-safe helpers (mirror info.py) ---
def text(p, key, default=""):
    v = p.get(key)
    return default if v is None else str(v)


def digits_only(value):
    return re.sub(r"[\s\-()+]", "", str(value or ""))


def is_phone_query(q):
    d = digits_only(q)
    return d.isdigit() and len(d) >= 7


def safe_filename(label):
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", label).strip("_").lower()
    return f"whitehacks_export_{slug or 'data'}.json"[:90]


def find_matches(participants, query, mentioned):
    """Return (matches, label) using the same auto-detect rules as .info."""
    # Discord mention only
    if not query and mentioned:
        uname = mentioned.name.lower()
        hits  = [p for p in participants if text(p, "Discord").strip().lower() == uname]
        return hits, f"discord {uname}"

    q  = query.strip()
    ql = q.lower()

    # Everyone
    if ql in ("all", "*", "everyone"):
        return list(participants), "all"

    # Email
    if "@" in q:
        return [p for p in participants if text(p, "Email").strip().lower() == ql], f"email {ql}"

    # Phone
    if is_phone_query(q):
        d = digits_only(q)
        return [p for p in participants if digits_only(text(p, "Phone")) == d], f"phone {d}"

    # Exact team
    if any(text(p, "Team Name").strip().lower() == ql for p in participants):
        return [p for p in participants if text(p, "Team Name").strip().lower() == ql], f"team {q}"

    # Exact school
    school = [p for p in participants if text(p, "School").strip().lower() == ql]
    if school:
        return school, f"school {q}"

    # Telegram / Discord username / name contains
    hits = [
        p for p in participants
        if text(p, "Telegram").strip().lower() == ql
        or text(p, "Discord").strip().lower() == ql
        or ql in text(p, "Full Name").strip().lower()
    ]
    return hits, f"match {q}"


def usage_embed():
    return discord.Embed(
        title="📤 `.export` — download participant JSON",
        description=(
            "Exports matching participants as a `.json` file in the exact format "
            "`.inject` reads — edit it and inject it straight back.\n\n"
            "**By person**\n"
            "`.export <email>` · `.export <phone>` · `.export <telegram>` · "
            "`.export <discord username>` · `.export @member`\n\n"
            "**By group**\n"
            "`.export <team name>` — a whole team\n"
            "`.export <school>` — everyone from a school\n"
            "`.export all` — every registered participant\n\n"
            "_Directors & Exco only._"
        ),
        color=discord.Color.teal()
    )


async def execute(client, message, args):
    try:
        # --- permission: Exco or Directors only ---
        author_role_ids = [role.id for role in message.author.roles]
        if not (EXCO_ROLE_ID in author_role_ids or DIRECTOR_ROLE_ID in author_role_ids):
            return await message.channel.send("❌ Permission denied. Directors and Exco only.", delete_after=5)

        participants = db.get(f"{DB_PREFIX}.participants") or []

        mentioned = message.mentions[0] if message.mentions else None
        text_args = [a for a in args if not re.fullmatch(r"<@!?\d+>", a)]

        # Help / no query
        if (text_args and text_args[0].lower() in ("help", "--help", "-h", "?")) or (not text_args and not mentioned):
            return await message.channel.send(embed=usage_embed())

        if not participants:
            return await message.channel.send("📭 No participants in the database to export.")

        query = " ".join(text_args).strip()
        matches, label = find_matches(participants, query, mentioned)

        if not matches:
            return await message.channel.send(embed=discord.Embed(
                title="❌ Nothing to Export",
                description=(
                    f"No participants matched `{query or (mentioned.mention if mentioned else '')}`.\n"
                    "Try an email, phone, team, school, Telegram/Discord handle, `@mention`, or `all`. "
                    "Run `.export help` for options."
                ),
                color=discord.Color.red()
            ))

        payload = json.dumps(matches, indent=2, ensure_ascii=False)
        buffer  = io.BytesIO(payload.encode("utf-8"))
        file    = discord.File(buffer, filename=safe_filename(label))

        embed = discord.Embed(
            title="📤 Export Ready",
            description=(
                f"Exported **{len(matches)}** participant(s) for `{label}`.\n"
                "Edit the attached file and re-add with `.inject` (attach the `.json`)."
            ),
            color=discord.Color.green()
        )
        embed.set_footer(text=f"Whitehacks 2026 | Exported by {message.author}")
        await message.channel.send(embed=embed, file=file)

    except Exception as e:
        await client.errHandler(client, message, e)
