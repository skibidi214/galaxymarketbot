import asyncio
import discord
from discord.ext import commands
from discord import app_commands
import json

TOKEN = "MTQ4MTQyNjQ3Nzc2NDMxMzMzMA.GK7AMf.F6JVNslUhL_A35_sa_50EhM6aQXrkco5ag6XZs"

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

CONFIG_FILE = "config.json"


def load_config():
    try:
        with open(CONFIG_FILE) as f:
            return json.load(f)
    except:
        return {}


def save_config(data):
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=4)


config = load_config()


def is_ticket(channel):
    return channel.name.startswith("ticket-")


class CloseTicketView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Close Ticket", style=discord.ButtonStyle.red)
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):

        await interaction.response.send_message("Closing ticket...", ephemeral=True)
        await interaction.channel.delete()


class ConfirmCloseView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=30)

    @discord.ui.button(label="Confirm Close", style=discord.ButtonStyle.red)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):

        await interaction.channel.delete()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.gray)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):

        await interaction.response.send_message("Close cancelled.", ephemeral=True)


class TicketButton(discord.ui.Button):

    def __init__(self, label, category, color):

        styles = {
            "green": discord.ButtonStyle.green,
            "red": discord.ButtonStyle.red,
            "blue": discord.ButtonStyle.blurple,
            "gray": discord.ButtonStyle.gray
        }

        super().__init__(label=label, style=styles.get(color, discord.ButtonStyle.blurple))

        self.category_name = category

    async def callback(self, interaction: discord.Interaction):

        guild = interaction.guild
        user = interaction.user

        existing = discord.utils.get(guild.text_channels, name=f"ticket-{user.id}")

        if existing:
            await interaction.response.send_message(
                f"You already have a ticket: {existing.mention}",
                ephemeral=True
            )
            return

        category = discord.utils.get(guild.categories, name=self.category_name)

        if category is None:
            category = await guild.create_category(self.category_name)

        overwrites = {

            guild.default_role: discord.PermissionOverwrite(read_messages=False),

            user: discord.PermissionOverwrite(
                read_messages=True,
                send_messages=True
            )
        }

        channel = await guild.create_text_channel(
            name=f"ticket-{user.id}",
            category=category,
            overwrites=overwrites
        )

        await channel.send(
            f"{user.mention} Welcome to your ticket.",
            view=CloseTicketView()
        )

        await interaction.response.send_message(
            f"Ticket created: {channel.mention}",
            ephemeral=True
        )


class TicketPanel(discord.ui.View):

    def __init__(self, buttons):

        super().__init__(timeout=None)

        for b in buttons:
            self.add_item(
                TicketButton(
                    b["label"],
                    b["category"],
                    b["color"]
                )
            )


@bot.event
async def on_ready():

    await bot.tree.sync()
    print(f"Logged in as {bot.user}")
    print("Commands synced")


@bot.tree.command(name="ticketpanel_create", description="Create ticket panel config")
async def ticketpanel_create(interaction: discord.Interaction, description: str):

    guild_id = str(interaction.guild.id)

    config[guild_id] = {
        "description": description,
        "buttons": []
    }

    save_config(config)

    await interaction.response.send_message("Ticket panel configuration created.")


@bot.tree.command(name="ticketpanel_addbutton", description="Add a button to the ticket panel")
async def ticketpanel_addbutton(
    interaction: discord.Interaction,
    label: str,
    category: str,
    color: str
):

    guild_id = str(interaction.guild.id)

    config[guild_id]["buttons"].append({
        "label": label,
        "category": category,
        "color": color
    })

    save_config(config)

    await interaction.response.send_message("Button added to panel.")


@bot.tree.command(name="ticketpanel_send", description="Send the ticket panel")
async def ticketpanel_send(interaction: discord.Interaction):

    guild_id = str(interaction.guild.id)

    data = config[guild_id]

    embed = discord.Embed(
        title="Support Tickets",
        description=data["description"],
        color=discord.Color.blue()
    )

    view = TicketPanel(data["buttons"])

    await interaction.channel.send(embed=embed, view=view)

    await interaction.response.send_message("Panel sent.", ephemeral=True)



# ==============================
# MODERATION COMMANDS
# ==============================

warnings = {}

def is_admin(interaction):
    return interaction.user.guild_permissions.administrator


@bot.tree.command(name="ban", description="Ban a user")
async def ban(interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):

    if not is_admin(interaction):
        await interaction.response.send_message("You don't have permission.", ephemeral=True)
        return

    await member.ban(reason=reason)

    await interaction.response.send_message(
        f"{member.mention} has been banned.\nReason: {reason}"
    )


@bot.tree.command(name="kick", description="Kick a user")
async def kick(interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):

    if not is_admin(interaction):
        await interaction.response.send_message("You don't have permission.", ephemeral=True)
        return

    await member.kick(reason=reason)

    await interaction.response.send_message(
        f"{member.mention} has been kicked.\nReason: {reason}"
    )


@bot.tree.command(name="timeout", description="Timeout a user")
async def timeout(interaction: discord.Interaction, member: discord.Member, minutes: int, reason: str = "No reason provided"):

    if not is_admin(interaction):
        await interaction.response.send_message("You don't have permission.", ephemeral=True)
        return

    duration = discord.utils.utcnow() + discord.timedelta(minutes=minutes)

    await member.timeout(duration, reason=reason)

    await interaction.response.send_message(
        f"{member.mention} has been timed out for {minutes} minutes."
    )


@bot.tree.command(name="untimeout", description="Remove timeout")
async def untimeout(interaction: discord.Interaction, member: discord.Member):

    if not is_admin(interaction):
        await interaction.response.send_message("You don't have permission.", ephemeral=True)
        return

    await member.timeout(None)

    await interaction.response.send_message(
        f"Timeout removed from {member.mention}"
    )


@bot.tree.command(name="purge", description="Delete messages")
async def purge(interaction: discord.Interaction, amount: int):

    if not is_admin(interaction):
        await interaction.response.send_message("You don't have permission.", ephemeral=True)
        return

    await interaction.channel.purge(limit=amount)

    await interaction.response.send_message(
        f"Deleted {amount} messages.",
        ephemeral=True
    )


# WARN SYSTEM

@bot.tree.command(name="warn", description="Warn a user")
async def warn(interaction: discord.Interaction, member: discord.Member, reason: str):

    if not is_admin(interaction):
        await interaction.response.send_message("You don't have permission.", ephemeral=True)
        return

    if member.id not in warnings:
        warnings[member.id] = []

    warnings[member.id].append(reason)

    await interaction.response.send_message(
        f"{member.mention} has been warned.\nReason: {reason}"
    )


@bot.tree.command(name="warnings", description="See user warnings")
async def warnings_list(interaction: discord.Interaction, member: discord.Member):

    if member.id not in warnings or len(warnings[member.id]) == 0:
        await interaction.response.send_message("This user has no warnings.")
        return

    msg = "\n".join(warnings[member.id])

    await interaction.response.send_message(
        f"Warnings for {member.mention}:\n{msg}"
    )


@bot.tree.command(name="clearwarnings", description="Clear user warnings")
async def clearwarnings(interaction: discord.Interaction, member: discord.Member):

    if not is_admin(interaction):
        await interaction.response.send_message("You don't have permission.", ephemeral=True)
        return

    warnings[member.id] = []

    await interaction.response.send_message(
        f"Warnings cleared for {member.mention}"
    )


# USER INFO

@bot.tree.command(name="userinfo", description="Get user information")
async def userinfo(interaction: discord.Interaction, member: discord.Member):

    embed = discord.Embed(title="User Info", color=discord.Color.blue())

    embed.add_field(name="User", value=member.name)
    embed.add_field(name="ID", value=member.id)
    embed.add_field(name="Joined Server", value=member.joined_at)

    embed.set_thumbnail(url=member.avatar.url)

    await interaction.response.send_message(embed=embed)


# SERVER INFO

@bot.tree.command(name="serverinfo", description="Server information")
async def serverinfo(interaction: discord.Interaction):

    guild = interaction.guild

    embed = discord.Embed(title="Server Info", color=discord.Color.green())

    embed.add_field(name="Server Name", value=guild.name)
    embed.add_field(name="Members", value=guild.member_count)
    embed.add_field(name="Created", value=guild.created_at)

    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)

    await interaction.response.send_message(embed=embed)

import datetime

LOG_CHANNEL_NAME = "ticket-logs"


def is_ticket(channel):
    return channel.name.startswith("ticket-")


async def create_transcript(channel):

    messages = []
    async for message in channel.history(limit=None, oldest_first=True):
        messages.append(f"{message.author}: {message.content}")

    file_name = f"transcripts/{channel.name}.txt"

    with open(file_name, "w", encoding="utf-8") as f:
        for m in messages:
            f.write(m + "\n")

    return file_name


# RENAME

@bot.tree.command(name="rename", description="Rename this ticket")
async def rename(interaction: discord.Interaction, new_name: str):

    if not is_ticket(interaction.channel):
        await interaction.response.send_message("This is not a ticket.", ephemeral=True)
        return

    await interaction.channel.edit(name=new_name)

    await interaction.response.send_message(
        f"Ticket renamed to **{new_name}**"
    )


@bot.tree.command(name="close", description="Close this ticket")
async def close(interaction: discord.Interaction):

    channel = interaction.channel

    # Check if it's a ticket
    if not channel.name.startswith("ticket"):
        await interaction.response.send_message(
            "❌ This command can only be used in ticket channels.",
            ephemeral=True
        )
        return

    await interaction.response.send_message("🔒 Closing ticket in 3 seconds...")

    await asyncio.sleep(3)

    await channel.delete()


# ADD USER

@bot.tree.command(name="add", description="Add user to ticket")
async def add(interaction: discord.Interaction, user: discord.Member):

    if not is_ticket(interaction.channel):
        await interaction.response.send_message("This is not a ticket.", ephemeral=True)
        return

    await interaction.channel.set_permissions(
        user,
        read_messages=True,
        send_messages=True
    )

    await interaction.response.send_message(
        f"{user.mention} added to the ticket."
    )


# REMOVE USER

@bot.tree.command(name="remove", description="Remove user from ticket")
async def remove(interaction: discord.Interaction, user: discord.Member):

    if not is_ticket(interaction.channel):
        await interaction.response.send_message("This is not a ticket.", ephemeral=True)
        return

    await interaction.channel.set_permissions(
        user,
        overwrite=None
    )

    await interaction.response.send_message(
        f"{user.mention} removed from the ticket."
    )


# CLAIM

@bot.tree.command(name="claim", description="Claim this ticket")
async def claim(interaction: discord.Interaction):

    if not is_ticket(interaction.channel):
        await interaction.response.send_message("This is not a ticket.", ephemeral=True)
        return

    await interaction.response.send_message(
        f"{interaction.user.mention} has claimed this ticket."
    )



# CLOSE REQUEST

class CloseRequestView(discord.ui.View):

    @discord.ui.button(label="Confirm Close", style=discord.ButtonStyle.red)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):

        transcript = await create_transcript(interaction.channel)

        log_channel = discord.utils.get(
            interaction.guild.text_channels,
            name=LOG_CHANNEL_NAME
        )

        if log_channel:

            await log_channel.send(
                f"Ticket closed: {interaction.channel.name}",
                file=discord.File(transcript)
            )

        await interaction.channel.delete()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.gray)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):

        await interaction.response.send_message("Close cancelled.", ephemeral=True)


@bot.tree.command(name="closerequest", description="Request to close ticket")
async def closerequest(interaction: discord.Interaction):

    if not is_ticket(interaction.channel):
        await interaction.response.send_message("This is not a ticket.", ephemeral=True)
        return

    embed = discord.Embed(
        title="Close Ticket",
        description="Do you really want to close this ticket?",
        color=discord.Color.red()
    )

    await interaction.response.send_message(
        embed=embed,
        view=CloseRequestView()
    )

import random
import asyncio
from datetime import datetime, timedelta

active_giveaways = {}

class GiveawayView(discord.ui.View):
    def __init__(self, message_id):
        super().__init__(timeout=None)
        self.message_id = message_id

    @discord.ui.button(label="Enter Giveaway", style=discord.ButtonStyle.green, custom_id="enter_giveaway")
    async def enter(self, interaction: discord.Interaction, button: discord.ui.Button):

        giveaway = active_giveaways.get(self.message_id)

        if interaction.user.id in giveaway["entries"]:
            await interaction.response.send_message("You are already entered.", ephemeral=True)
            return

        giveaway["entries"].append(interaction.user.id)

        await interaction.response.send_message("You entered the giveaway!", ephemeral=True)

    @discord.ui.button(label="Leave Giveaway", style=discord.ButtonStyle.red, custom_id="leave_giveaway")
    async def leave(self, interaction: discord.Interaction, button: discord.ui.Button):

        giveaway = active_giveaways.get(self.message_id)

        if interaction.user.id not in giveaway["entries"]:
            await interaction.response.send_message("You are not entered.", ephemeral=True)
            return

        giveaway["entries"].remove(interaction.user.id)

        await interaction.response.send_message("You left the giveaway.", ephemeral=True)


@bot.tree.command(name="giveaway", description="Start a giveaway")
@app_commands.describe(
    prize="Prize of the giveaway",
    description="Description of the giveaway",
    winners="Number of winners",
    duration_days="Duration in days (max 30)"
)
async def giveaway(interaction: discord.Interaction, prize: str, description: str, winners: int, duration_days: int):

    if duration_days > 30:
        await interaction.response.send_message("Maximum giveaway duration is 30 days.", ephemeral=True)
        return

    end_time = datetime.utcnow() + timedelta(days=duration_days)

    embed = discord.Embed(
        title="🎉 Giveaway",
        description=f"**Prize:** {prize}\n\n{description}",
        color=discord.Color.blue()
    )

    embed.add_field(name="Winners", value=str(winners))
    embed.add_field(name="Ends", value=f"<t:{int(end_time.timestamp())}:R>")
    embed.set_footer(text="Click the button to enter!")

    view = GiveawayView(None)

    await interaction.response.send_message("Giveaway started!", ephemeral=True)

    msg = await interaction.channel.send(embed=embed, view=view)

    view.message_id = msg.id

    active_giveaways[msg.id] = {
        "entries": [],
        "winners": winners,
        "end": end_time,
        "channel": interaction.channel.id,
        "prize": prize
    }

    await asyncio.sleep(duration_days * 86400)

    giveaway_data = active_giveaways.get(msg.id)

    if not giveaway_data:
        return

    entries = giveaway_data["entries"]

    if len(entries) == 0:
        await interaction.channel.send("No one entered the giveaway.")
        return

    winners_list = random.sample(entries, min(giveaway_data["winners"], len(entries)))

    winner_mentions = ", ".join(f"<@{w}>" for w in winners_list)

    await interaction.channel.send(
        f"🎉 Congratulations {winner_mentions}! You won **{giveaway_data['prize']}**!"
    )

    del active_giveaways[msg.id]

@bot.tree.command(name="embed", description="Create a custom embed message")
@app_commands.describe(
    title="Title of the embed",
    description="Description of the embed",
    color="Hex color (example: FF0000)",
    footer="Footer text",
    image="Image URL",
    thumbnail="Thumbnail URL"
)
async def embed(
    interaction: discord.Interaction,
    title: str,
    description: str,
    color: str = None,
    footer: str = None,
    image: str = None,
    thumbnail: str = None
):

    try:
        embed_color = int(color, 16) if color else 0x2b2d31
    except:
        await interaction.response.send_message(
            "Invalid color. Use HEX like FF0000",
            ephemeral=True
        )
        return

    embed = discord.Embed(
        title=title,
        description=description,
        color=embed_color
    )

    if footer:
        embed.set_footer(text=footer)

    if image:
        embed.set_image(url=image)

    if thumbnail:
        embed.set_thumbnail(url=thumbnail)

    await interaction.response.send_message("Embed sent.", ephemeral=True)

    await interaction.channel.send(embed=embed)


@bot.tree.command(name="unban", description="Unban a user")
@app_commands.describe(user_id="ID of the user to unban")
@app_commands.checks.has_permissions(ban_members=True)

async def unban(interaction: discord.Interaction, user_id: str):

    try:
        user = await bot.fetch_user(int(user_id))
        await interaction.guild.unban(user)

        await interaction.response.send_message(
            f"✅ {user} has been unbanned."
        )

    except:
        await interaction.response.send_message(
            "❌ Could not unban that user. Check the ID.",
            ephemeral=True
        )


import random

# GAY RATE
@bot.tree.command(name="gayrate", description="Check how gay someone is")
async def gayrate(interaction: discord.Interaction, user: discord.Member):

    percent = random.randint(0,100)

    embed = discord.Embed(
        title="🏳️‍🌈 Gay Rate Machine",
        description=f"{user.mention} is **{percent}% gay**",
        color=discord.Color.pink()
    )

    await interaction.response.send_message(embed=embed)


# SIMP RATE
@bot.tree.command(name="simprate", description="Check how much someone simps")
async def simprate(interaction: discord.Interaction, user: discord.Member):

    percent = random.randint(0,100)

    embed = discord.Embed(
        title="💘 Simp Detector",
        description=f"{user.mention} is **{percent}% simp**",
        color=discord.Color.red()
    )

    await interaction.response.send_message(embed=embed)


# HOW COOL
@bot.tree.command(name="howcool", description="Check how cool someone is")
async def howcool(interaction: discord.Interaction, user: discord.Member):

    percent = random.randint(0,100)

    embed = discord.Embed(
        title="😎 Coolness Test",
        description=f"{user.mention} is **{percent}% cool**",
        color=discord.Color.blue()
    )

    await interaction.response.send_message(embed=embed)


# SHIP
@bot.tree.command(name="ship", description="Ship two users")
async def ship(interaction: discord.Interaction, user1: discord.Member, user2: discord.Member):

    percent = random.randint(0,100)

    embed = discord.Embed(
        title="💖 Love Calculator",
        description=f"{user1.mention} ❤️ {user2.mention}\n\nCompatibility: **{percent}%**",
        color=discord.Color.magenta()
    )

    await interaction.response.send_message(embed=embed)


# 8BALL
@bot.tree.command(name="8ball", description="Ask the magic 8ball")
async def eightball(interaction: discord.Interaction, question: str):

    responses = [
        "Yes",
        "No",
        "Maybe",
        "Definitely",
        "I don't think so",
        "Ask again later",
        "Absolutely",
        "Very unlikely"
    ]

    answer = random.choice(responses)

    embed = discord.Embed(
        title="🎱 Magic 8Ball",
        description=f"**Question:** {question}\n\n**Answer:** {answer}",
        color=discord.Color.purple()
    )

    await interaction.response.send_message(embed=embed)


# COIN FLIP
@bot.tree.command(name="coinflip", description="Flip a coin")
async def coinflip(interaction: discord.Interaction):

    result = random.choice(["Heads", "Tails"])

    embed = discord.Embed(
        title="🪙 Coin Flip",
        description=f"The coin landed on **{result}**",
        color=discord.Color.gold()
    )

    await interaction.response.send_message(embed=embed)



import os
bot.run(os.getenv("MTQ4MTQyNjQ3Nzc2NDMxMzMzMA.GK7AMf.F6JVNslUhL_A35_sa_50EhM6aQXrkco5ag6XZs"))