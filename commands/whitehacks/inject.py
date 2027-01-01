import json
import re
from errorHandler import ErrorHandler
from functions import permissionCheck
from database.handler import db
import discord

cmd_name = "inject"

# --- VALIDATION HELPER FUNCTIONS ---

import unicodedata

def sanitize_string(val):
    """Strips hidden/non-printable Unicode characters."""
    if not val:
        return val
    return ''.join(c for c in str(val) if unicodedata.category(c) not in ('Cf', 'Cc'))

def is_valid_string(val):
    """Checks if a string is present and not a 'Nil' equivalent."""
    if not val:
        return False
    # Check against common blank/nil filler words
    if str(val).strip().lower() in ['nil', 'n/a', 'na', 'none', '-', 'null']:
        return False
    return True

def is_valid_email(email):
    """Basic regex check for a valid email."""
    if not is_valid_string(email):
        return False
    return bool(re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', str(email).strip()))

def is_valid_phone(phone):
    """Validates Singaporean (8/9xxxxxxx) or International (+xxx...) phone numbers."""
    if not is_valid_string(phone):
        return False
    
    # Remove spaces, dashes, and parentheses
    clean_phone = re.sub(r'[\s\-()]+', '', str(phone))
    
    # SG format: starts with 8 or 9, exactly 8 digits total
    if re.match(r'^[89]\d{7}$', clean_phone):
        return True
    
    # International format: starts with +, followed by 10 to 15 digits
    if re.match(r'^\+\d{10,15}$', clean_phone):
        return True
        
    return False

# --- MAIN COMMAND LOGIC ---
async def execute(client, message, args):
    try:
        # 1. Admin Permission Check
        if not permissionCheck(message, 'administrator'):
            return await message.channel.send("❌ Permission denied. Administrators only.", delete_after=5)
        
        # 2. Attachment OR Inline JSON Check
        raw_string = None

        if message.attachments:
            attachment = message.attachments[0]
            if not attachment.filename.endswith('.json'):
                return await message.channel.send("❌ Invalid file format. Please attach a `.json` file.", delete_after=5)
            file_content = await attachment.read()
            raw_string = file_content.decode('utf-8')

        elif args:
            # Join all args in case the JSON was split across "words"
            inline_text = " ".join(args).strip()
            
            # Strip markdown code blocks if user wrapped it in ```json ... ``` or ``` ... ```
            inline_text = re.sub(r'^```(?:json)?\s*', '', inline_text)
            inline_text = re.sub(r'\s*```$', '', inline_text)
            
            raw_string = inline_text

        else:
            return await message.channel.send(
                "❌ Please either attach a `.json` file **or** paste your JSON directly after the command.\n"
                "**Usage:** `.inject <json>` or `.inject` with a `.json` attachment.",
                delete_after=10
            )

        # 3. Parse JSON (shared for both input methods)
        try:
            clean_string = re.sub(r'//.*?\n|/\*.*?\*/', '', raw_string, flags=re.S)
            data = json.loads(clean_string)
        except json.JSONDecodeError:
            return await message.channel.send("❌ Failed to parse JSON. Ensure the data is formatted correctly.", delete_after=5)

        # Normalize data so it's always a list (handles single object vs array of objects)
        if isinstance(data, dict):
            data = [data]
        elif not isinstance(data, list):
            return await message.channel.send("❌ JSON must be a single dictionary object or an array of objects.", delete_after=5)

        # 4. Fetch Existing Database
        DB_PREFIX = "Whitehacks2026"
        existing_participants = db.get(f"{DB_PREFIX}.participants") or []

        # Build map using the SAME composite key format used during injection.
        # Key on Full Name + Team Name only: these are stable even when Email /
        # Discord are blank or get filled in later, so re-injecting an updated
        # CSV merges into the existing person instead of creating a duplicate.
        # (sanitize_string returns None for None input, hence the `or ""` guard.)
        def make_composite_key(p):
            name_u = (sanitize_string(p.get("Full Name")) or "").strip().lower()
            team_u = (p.get("Team Name") or "").strip().lower()
            return f"{name_u}|{team_u}"

        participant_map = {
            make_composite_key(p): p
            for p in existing_participants
        }

        added_count     = 0
        updated_count   = 0
        skipped_count   = 0
        unchanged_count = 0
        flagged_count   = 0   # added/updated but missing a valid email or discord

        # 5. Process New Data
        for entry in data:
            # Full Name is the ONLY hard requirement — without it we can neither
            # store nor sensibly display the person.
            name = sanitize_string(entry.get("Full Name"))
            if not is_valid_string(name):
                skipped_count += 1
                continue

            # Email and Discord are needed for verification, but a missing or
            # malformed value must NOT drop the person. Store None instead so the
            # rest of the system can flag "needs a valid email / discord".
            email_raw   = sanitize_string(entry.get("Email"))
            discord_raw = sanitize_string(entry.get("Discord"))

            entry["Full Name"] = name
            entry["Email"]     = email_raw   if is_valid_email(email_raw)    else None
            entry["Discord"]   = discord_raw if is_valid_string(discord_raw) else None
            if entry["Email"] is None or entry["Discord"] is None:
                flagged_count += 1

            composite_key = make_composite_key(entry)

            if composite_key in participant_map:
                existing = dict(participant_map[composite_key])
                changed  = False
                # Only overwrite a field when the incoming value is non-empty, so
                # re-injecting the CSV never wipes data that was filled in later
                # (e.g. an email added through the .info fill-in buttons).
                for k, v in entry.items():
                    if v is None or (isinstance(v, str) and not v.strip()):
                        continue
                    if str(existing.get(k, "")) != str(v):
                        existing[k] = v
                        changed = True
                participant_map[composite_key] = existing
                if changed:
                    updated_count += 1
                else:
                    unchanged_count += 1
            else:
                participant_map[composite_key] = entry
                added_count += 1
        # 6. Save Back to Database
        final_list = list(participant_map.values())
        db.set(f"{DB_PREFIX}.participants", final_list)

        # 7. Success Output
        embed = discord.Embed(
            title="💾 Database Injection Complete",
            color=discord.Color.green()
        )
        embed.add_field(name="Added",               value=f"`{added_count}`",     inline=True)
        embed.add_field(name="Updated",             value=f"`{updated_count}`",   inline=True)
        embed.add_field(name="Unchanged",           value=f"`{unchanged_count}`", inline=True)
        embed.add_field(name="Skipped (No Name)",   value=f"`{skipped_count}`",   inline=True)
        embed.add_field(name="Missing Email/Discord", value=f"`{flagged_count}`", inline=True)

        await message.channel.send(embed=embed)

    except Exception as e:
        # Pass to your standard error handler
        await client.errHandler(client, message, e)