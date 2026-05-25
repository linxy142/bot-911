import discord
import json
import asyncio
import datetime
import re
import os
from dotenv import load_dotenv

load_dotenv()

# Load config
with open('config.json', 'r', encoding='utf-8') as f:
    config = json.load(f)

TOKEN = os.getenv('TOKEN')
SERVER_ID = config.get('SERVER_ID')
ROLE_ID = config['ROLE_ID']
WELCOME_CHANNEL_ID = config['WELCOME_CHANNEL_ID']
SERVER_NAME = config['SERVER_NAME']
BOOSTER_ROLE_ID = config.get('BOOSTER_ROLE_ID')

LOGS = config.get('LOGS', {})

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.moderation = True
intents.voice_states = True

client = discord.Client(intents=intents)

async def send_embed_log(guild, log_type, embed):
    log_channel_id = LOGS.get(log_type)
    if not log_channel_id:
        return
    channel = guild.get_channel(log_channel_id)
    if channel:
        try:
            await channel.send(embed=embed)
        except Exception:
            pass

def create_embed(title, color, description=None):
    embed = discord.Embed(title=title, color=color, timestamp=datetime.datetime.now(datetime.timezone.utc))
    if description:
        embed.description = description
    return embed

BAD_WORDS_EXACT = ["قحبه", "شرموطه", "شرموط", "ks", "كس", "قحبة"]
BAD_PHRASES = ["كس امك", "ابن حرام", "يا شرموطه", "ks amk"]

def contains_bad_word(text):
    text_lower = text.lower()
    
    for phrase in BAD_PHRASES:
        if re.search(r'\b' + re.escape(phrase) + r'\b', text_lower):
            return True

    words = re.findall(r'\w+', text_lower)
    for word in words:
        if word in BAD_WORDS_EXACT:
            return True
            
    return False

@client.event
async def on_ready():
    print(f'Logged in as {client.user}')

@client.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    # Check for bad words
    if contains_bad_word(message.content):
        # 1. Delete message
        try:
            await message.delete()
        except Exception:
            pass
            
        # 2. Timeout the user for 5 minutes
        if isinstance(message.author, discord.Member):
            try:
                duration = datetime.timedelta(minutes=5)
                await message.author.timeout(duration, reason="Auto-Moderation: Bad word usage")
            except Exception as e:
                print(f"Failed to timeout {message.author}: {e}")

@client.event
async def on_member_join(member):
    # Auto role
    role = member.guild.get_role(ROLE_ID)
    if role:
        try:
            await member.add_roles(role)
        except Exception:
            pass

    # Welcome message
    channel = member.guild.get_channel(WELCOME_CHANNEL_ID)
    if channel:
        member_count = member.guild.member_count
        welcome_message = f"**Welcome** {member.mention}\n**Member : {member_count}**\n**{SERVER_NAME}**"
        try:
            await channel.send(welcome_message)
        except Exception:
            pass

@client.event
async def on_member_remove(member):
    await asyncio.sleep(1)
    try:
        async for entry in member.guild.audit_logs(limit=3, action=discord.AuditLogAction.kick):
            if entry.target.id == member.id:
                reason = entry.reason if entry.reason else "No reason provided"
                embed = create_embed("👢 Member Kicked", discord.Color.red())
                embed.add_field(name="Member", value=member.mention, inline=True)
                embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                embed.add_field(name="Reason", value=reason, inline=False)
                embed.set_thumbnail(url=member.display_avatar.url)
                await send_embed_log(member.guild, "KICK", embed)
                return
    except Exception:
        pass

@client.event
async def on_member_update(before, after):
    # Booster
    if BOOSTER_ROLE_ID and before.premium_since is None and after.premium_since is not None:
        role = after.guild.get_role(BOOSTER_ROLE_ID)
        if role:
            try:
                await after.add_roles(role)
            except Exception:
                pass

    # Timeout
    if not before.is_timed_out() and after.is_timed_out():
        await asyncio.sleep(1)
        try:
            async for entry in after.guild.audit_logs(limit=3, action=discord.AuditLogAction.member_update):
                if entry.target.id == after.id and hasattr(entry.after, 'timed_out_until'):
                    reason = entry.reason if entry.reason else "No reason provided"
                    embed = create_embed("🔇 Timeout Given", discord.Color.orange())
                    embed.add_field(name="Member", value=after.mention, inline=True)
                    embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                    embed.add_field(name="Reason", value=reason, inline=False)
                    embed.add_field(name="Until", value=discord.utils.format_dt(after.timed_out_until), inline=False)
                    embed.set_thumbnail(url=after.display_avatar.url)
                    await send_embed_log(after.guild, "TIMEOUT", embed)
                    return
        except Exception:
            pass
    elif before.is_timed_out() and not after.is_timed_out():
        await asyncio.sleep(1)
        try:
            async for entry in after.guild.audit_logs(limit=3, action=discord.AuditLogAction.member_update):
                if entry.target.id == after.id and not hasattr(entry.after, 'timed_out_until'):
                    embed = create_embed("🔊 Timeout Removed", discord.Color.green())
                    embed.add_field(name="Member", value=after.mention, inline=True)
                    embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                    embed.set_thumbnail(url=after.display_avatar.url)
                    await send_embed_log(after.guild, "TIMEOUT", embed)
                    return
        except Exception:
            pass

    # Nickname change
    if before.nick != after.nick:
        old_nick = before.nick if before.nick else before.name
        new_nick = after.nick if after.nick else after.name
        embed = create_embed("📝 Nickname Changed", discord.Color.blue())
        embed.add_field(name="Member", value=after.mention, inline=False)
        embed.add_field(name="Before", value=old_nick, inline=True)
        embed.add_field(name="After", value=new_nick, inline=True)
        embed.set_thumbnail(url=after.display_avatar.url)
        await send_embed_log(after.guild, "NICKNAME", embed)

    # Role updates (Give / Remove)
    added_roles = set(after.roles) - set(before.roles)
    removed_roles = set(before.roles) - set(after.roles)
    
    if added_roles:
        await asyncio.sleep(1)
        try:
            async for entry in after.guild.audit_logs(limit=3, action=discord.AuditLogAction.member_role_update):
                if entry.target.id == after.id:
                    for role in added_roles:
                        embed = create_embed("➕ Role Given", discord.Color.green())
                        embed.add_field(name="Member", value=after.mention, inline=True)
                        embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                        embed.add_field(name="Role", value=role.mention, inline=False)
                        embed.set_thumbnail(url=after.display_avatar.url)
                        await send_embed_log(after.guild, "ROLE_GIVE", embed)
                    return
        except Exception:
            pass
            
    if removed_roles:
        await asyncio.sleep(1)
        try:
            async for entry in after.guild.audit_logs(limit=3, action=discord.AuditLogAction.member_role_update):
                if entry.target.id == after.id:
                    for role in removed_roles:
                        embed = create_embed("➖ Role Removed", discord.Color.red())
                        embed.add_field(name="Member", value=after.mention, inline=True)
                        embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                        embed.add_field(name="Role", value=role.mention, inline=False)
                        embed.set_thumbnail(url=after.display_avatar.url)
                        await send_embed_log(after.guild, "ROLE_REMOVE", embed)
                    return
        except Exception:
            pass

@client.event
async def on_voice_state_update(member, before, after):
    # Server Mute
    if not before.mute and after.mute:
        await asyncio.sleep(1)
        try:
            async for entry in member.guild.audit_logs(limit=3, action=discord.AuditLogAction.member_update):
                if entry.target.id == member.id and getattr(entry.after, 'mute', False):
                    embed = create_embed("🎙️ Voice Muted", discord.Color.orange())
                    embed.add_field(name="Member", value=member.mention, inline=True)
                    embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                    embed.add_field(name="Channel", value=after.channel.mention if after.channel else "Unknown", inline=False)
                    embed.set_thumbnail(url=member.display_avatar.url)
                    await send_embed_log(member.guild, "VOICE", embed)
                    return
        except Exception:
            pass
    elif before.mute and not after.mute:
        await asyncio.sleep(1)
        try:
            async for entry in member.guild.audit_logs(limit=3, action=discord.AuditLogAction.member_update):
                if entry.target.id == member.id and getattr(entry.before, 'mute', False) and not getattr(entry.after, 'mute', True):
                    embed = create_embed("🎙️ Voice Unmuted", discord.Color.green())
                    embed.add_field(name="Member", value=member.mention, inline=True)
                    embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                    embed.add_field(name="Channel", value=after.channel.mention if after.channel else "Unknown", inline=False)
                    embed.set_thumbnail(url=member.display_avatar.url)
                    await send_embed_log(member.guild, "VOICE", embed)
                    return
        except Exception:
            pass
            
    # Voice Disconnect
    if before.channel is not None and after.channel is None:
        await asyncio.sleep(1)
        try:
            now = datetime.datetime.now(datetime.timezone.utc)
            async for entry in member.guild.audit_logs(limit=3, action=discord.AuditLogAction.member_disconnect):
                if (now - entry.created_at).total_seconds() < 5:
                    embed = create_embed("🔌 Disconnected from Voice", discord.Color.red())
                    embed.add_field(name="Member", value=member.mention, inline=True)
                    embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                    embed.add_field(name="Channel", value=before.channel.mention, inline=False)
                    embed.set_thumbnail(url=member.display_avatar.url)
                    await send_embed_log(member.guild, "VOICE", embed)
                    return
        except Exception:
            pass
            
    # Voice Move
    if before.channel is not None and after.channel is not None and before.channel.id != after.channel.id:
        await asyncio.sleep(1)
        try:
            now = datetime.datetime.now(datetime.timezone.utc)
            async for entry in member.guild.audit_logs(limit=3, action=discord.AuditLogAction.member_move):
                if (now - entry.created_at).total_seconds() < 5:
                    embed = create_embed("➡️ Moved in Voice", discord.Color.blue())
                    embed.add_field(name="Member", value=member.mention, inline=True)
                    embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                    embed.add_field(name="From", value=before.channel.mention, inline=False)
                    embed.add_field(name="To", value=after.channel.mention, inline=False)
                    embed.set_thumbnail(url=member.display_avatar.url)
                    await send_embed_log(member.guild, "VOICE", embed)
                    return
        except Exception:
            pass

@client.event
async def on_member_ban(guild, user):
    await asyncio.sleep(1)
    try:
        async for entry in guild.audit_logs(limit=3, action=discord.AuditLogAction.ban):
            if entry.target.id == user.id:
                reason = entry.reason if entry.reason else "No reason provided"
                embed = create_embed("🔨 Member Banned", discord.Color.dark_red())
                embed.add_field(name="Member", value=user.mention, inline=True)
                embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                embed.add_field(name="Reason", value=reason, inline=False)
                if user.display_avatar:
                    embed.set_thumbnail(url=user.display_avatar.url)
                await send_embed_log(guild, "BAN", embed)
                return
    except Exception:
        pass

@client.event
async def on_member_unban(guild, user):
    await asyncio.sleep(1)
    try:
        async for entry in guild.audit_logs(limit=3, action=discord.AuditLogAction.unban):
            if entry.target.id == user.id:
                embed = create_embed("🔓 Member Unbanned", discord.Color.green())
                embed.add_field(name="Member", value=user.mention, inline=True)
                embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                if user.display_avatar:
                    embed.set_thumbnail(url=user.display_avatar.url)
                await send_embed_log(guild, "UNBAN", embed)
                return
    except Exception:
        pass

@client.event
async def on_message_delete(message):
    if message.author.bot or not message.guild:
        return
    embed = create_embed("🗑️ Message Deleted", discord.Color.red(), description=message.content[:4000])
    embed.add_field(name="Author", value=message.author.mention, inline=True)
    embed.add_field(name="Channel", value=message.channel.mention, inline=True)
    embed.set_thumbnail(url=message.author.display_avatar.url)
    await send_embed_log(message.guild, "MSG_DELETE", embed)

@client.event
async def on_message_edit(before, after):
    if before.author.bot or not before.guild or before.content == after.content:
        return
    embed = create_embed("✏️ Message Edited", discord.Color.blue())
    embed.add_field(name="Author", value=before.author.mention, inline=True)
    embed.add_field(name="Channel", value=before.channel.mention, inline=True)
    
    before_content = before.content[:1020] + "..." if len(before.content) > 1024 else before.content
    after_content = after.content[:1020] + "..." if len(after.content) > 1024 else after.content
    
    embed.add_field(name="Before", value=before_content or "*Empty*", inline=False)
    embed.add_field(name="After", value=after_content or "*Empty*", inline=False)
    embed.set_thumbnail(url=before.author.display_avatar.url)
    await send_embed_log(before.guild, "MSG_EDIT", embed)

@client.event
async def on_guild_role_delete(role):
    await asyncio.sleep(1)
    try:
        async for entry in role.guild.audit_logs(limit=3, action=discord.AuditLogAction.role_delete):
            if entry.target.id == role.id:
                embed = create_embed("🗑️ Role Deleted", discord.Color.red())
                embed.add_field(name="Role Name", value=role.name, inline=True)
                embed.add_field(name="Moderator", value=entry.user.mention, inline=True)
                await send_embed_log(role.guild, "ROLE_DELETE", embed)
                return
    except Exception:
        pass

client.run(TOKEN)
