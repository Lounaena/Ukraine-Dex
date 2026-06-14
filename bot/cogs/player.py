import discord
from discord.ext import commands
import json
from database import (
    get_profile, update_description, update_setting,
    get_cosmic_dust, count_user_balls, get_user_catches, get_all_achievements,
    get_user_achievement_ids, add_friend, remove_friend, get_friends,
    add_block, remove_block, get_blocks, is_blocked, delete_player_data,
    get_user_ball_instances, get_trade_history
)


class PlayerCog(commands.Cog, name="Player"):
    def __init__(self, bot):
        self.bot = bot

    # ── Profile ───────────────────────────────────────────────────────────────

    @commands.hybrid_group(name="player", invoke_without_command=True)
    async def player(self, ctx):
        await ctx.send("Commands: `ua.player profile`, `ua.player stats`, `ua.player change_desc`, "
                       "`ua.player privacy`, `ua.player friend`, `ua.player block`, "
                       "`ua.player mention policy`, `ua.player donation policy`, "
                       "`ua.player delete`, `ua.player export`")

    @player.command(name="profile")
    async def player_profile(self, ctx, user: discord.Member = None):
        user = user or ctx.author
        profile = get_profile(user.id)
        if not profile:
            await ctx.send(f"{user.display_name} has no profile yet.")
            return
        uid, desc, dust, privacy, mention_pol, donation_pol = profile
        if privacy == 'private' and user != ctx.author:
            await ctx.send(f"🔒 {user.display_name}'s profile is private.")
            return
        total = count_user_balls(user.id)
        caught_types = len(get_user_catches(user.id))
        earned = len(get_user_achievement_ids(user.id))
        embed = discord.Embed(
            title=f"🇺🇦 {user.display_name}'s Profile",
            description=desc or "*No description set.*",
            color=discord.Color.blue()
        )
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.add_field(name="🌻 Sunflowers", value=str(dust))
        embed.add_field(name="🔢 Total Balls", value=str(total))
        embed.add_field(name="🎯 Unique Types", value=str(caught_types))
        embed.add_field(name="🏆 Achievements", value=str(earned))
        embed.add_field(name="🔒 Privacy", value=privacy)
        await ctx.send(embed=embed)

    @player.command(name="stats")
    async def player_stats(self, ctx, user: discord.Member = None):
        user = user or ctx.author
        total = count_user_balls(user.id)
        catches = get_user_catches(user.id)
        unique = len(catches)
        dust = get_cosmic_dust(user.id)
        trades = get_trade_history(user.id, limit=100)
        completed_trades = sum(1 for t in trades if t[3] == 'completed')
        earned = len(get_user_achievement_ids(user.id))
        embed = discord.Embed(title=f"📊 {user.display_name}'s Stats", color=discord.Color.blue())
        embed.add_field(name="Total Balls", value=str(total))
        embed.add_field(name="Unique Types", value=str(unique))
        embed.add_field(name="🌻 Sunflowers", value=str(dust))
        embed.add_field(name="Completed Trades", value=str(completed_trades))
        embed.add_field(name="Achievements", value=str(earned))
        await ctx.send(embed=embed)

    @player.command(name="change_desc")
    async def player_change_desc(self, ctx, *, description: str):
        if len(description) > 200:
            await ctx.send("❌ Description too long (max 200 characters).")
            return
        update_description(ctx.author.id, description)
        await ctx.send("✅ Description updated!")

    @player.command(name="privacy")
    async def player_privacy(self, ctx, setting: str = None):
        options = ('public', 'private')
        if setting not in options:
            await ctx.send(f"Options: `public` or `private`")
            return
        update_setting(ctx.author.id, 'privacy', setting)
        await ctx.send(f"✅ Privacy set to **{setting}**.")

    @player.command(name="delete")
    async def player_delete(self, ctx):
        embed = discord.Embed(
            title="⚠️ Delete Account",
            description="This will permanently delete **all** your balls, achievements, profile, friends, and blocks.\n\n"
                        "Reply with `CONFIRM DELETE` in the next 30 seconds to proceed.",
            color=discord.Color.red()
        )
        await ctx.send(embed=embed)
        def check(m): return m.author == ctx.author and m.channel == ctx.channel and m.content == "CONFIRM DELETE"
        try:
            await self.bot.wait_for('message', check=check, timeout=30)
        except:
            await ctx.send("❌ Deletion cancelled.")
            return
        delete_player_data(ctx.author.id)
        await ctx.send("✅ All your data has been deleted.")

    @player.command(name="export")
    async def player_export(self, ctx):
        profile = get_profile(ctx.author.id)
        catches = get_user_catches(ctx.author.id)
        instances, _ = get_user_ball_instances(ctx.author.id, page=0, page_size=9999)
        achievements = list(get_user_achievement_ids(ctx.author.id))
        friends = get_friends(ctx.author.id)
        blocks = get_blocks(ctx.author.id)
        trades = get_trade_history(ctx.author.id, limit=100)
        data = {
            "user_id": ctx.author.id,
            "profile": {"description": profile[1], "sunflowers": profile[2], "privacy": profile[3]} if profile else {},
            "catches": [{"ball_name": n, "count": c} for n, c in catches],
            "instances": [{"id": i[0], "ball_name": i[1], "caught_at": i[2], "is_favorite": bool(i[3])} for i in instances],
            "achievements": achievements,
            "friends": friends,
            "blocks": blocks,
            "trades": [{"id": t[0], "initiator": t[1], "receiver": t[2], "status": t[3], "date": t[4]} for t in trades],
        }
        json_bytes = json.dumps(data, indent=2).encode()
        file = discord.File(fp=__import__('io').BytesIO(json_bytes), filename=f"ukrainedex_{ctx.author.id}.json")
        try:
            await ctx.author.send("📦 Here is your data export:", file=file)
            await ctx.send("✅ Data export sent to your DMs!")
        except discord.Forbidden:
            await ctx.send("❌ I couldn't DM you. Please open your DMs.")

    # ── Mention policy ────────────────────────────────────────────────────────

    @player.group(name="mention", invoke_without_command=True)
    async def mention(self, ctx):
        await ctx.send("Usage: `ua.player mention policy <always|on_spawn|never>`")

    @mention.command(name="policy")
    async def mention_policy(self, ctx, setting: str):
        options = ('always', 'on_spawn', 'never')
        if setting not in options:
            await ctx.send(f"Options: `always`, `on_spawn`, `never`")
            return
        update_setting(ctx.author.id, 'mention_policy', setting)
        await ctx.send(f"✅ Mention policy set to **{setting}**.")

    # ── Donation policy ───────────────────────────────────────────────────────

    @player.group(name="donation", invoke_without_command=True)
    async def donation(self, ctx):
        await ctx.send("Usage: `ua.player donation policy <always|friends|nobody>`")

    @donation.command(name="policy")
    async def donation_policy(self, ctx, setting: str):
        options = ('always', 'friends', 'nobody')
        if setting not in options:
            await ctx.send(f"Options: `always`, `friends`, `nobody`")
            return
        update_setting(ctx.author.id, 'donation_policy', setting)
        await ctx.send(f"✅ Donation policy set to **{setting}**.")

    # ── Friends ───────────────────────────────────────────────────────────────

    @player.group(name="friend", invoke_without_command=True)
    async def friend(self, ctx):
        await ctx.send("Commands: `ua.player friend add <@user>`, `ua.player friend remove <@user>`, `ua.player friend list`")

    @friend.command(name="add")
    async def friend_add(self, ctx, user: discord.Member):
        if user == ctx.author or user.bot:
            await ctx.send("Invalid user.")
            return
        add_friend(ctx.author.id, user.id)
        await ctx.send(f"✅ Added **{user.display_name}** as a friend!")

    @friend.command(name="remove")
    async def friend_remove(self, ctx, user: discord.Member):
        remove_friend(ctx.author.id, user.id)
        await ctx.send(f"Removed **{user.display_name}** from friends.")

    @friend.command(name="list")
    async def friend_list(self, ctx):
        friends = get_friends(ctx.author.id)
        if not friends:
            await ctx.send("You have no friends added yet.")
            return
        lines = []
        for fid in friends:
            u = self.bot.get_user(fid) or await self.bot.fetch_user(fid)
            lines.append(u.mention if u else str(fid))
        embed = discord.Embed(title="👥 Your Friends", description="\n".join(lines), color=discord.Color.blue())
        await ctx.send(embed=embed)

    # ── Blocks ────────────────────────────────────────────────────────────────

    @player.group(name="block", invoke_without_command=True)
    async def block(self, ctx):
        await ctx.send("Commands: `ua.player block add <@user>`, `ua.player block remove <@user>`, `ua.player block list`")

    @block.command(name="add")
    async def block_add(self, ctx, user: discord.Member):
        if user == ctx.author or user.bot:
            await ctx.send("Invalid user.")
            return
        add_block(ctx.author.id, user.id)
        await ctx.send(f"🚫 Blocked **{user.display_name}**.")

    @block.command(name="remove")
    async def block_remove(self, ctx, user: discord.Member):
        remove_block(ctx.author.id, user.id)
        await ctx.send(f"Unblocked **{user.display_name}**.")

    @block.command(name="list")
    async def block_list(self, ctx):
        blocks = get_blocks(ctx.author.id)
        if not blocks:
            await ctx.send("You haven't blocked anyone.")
            return
        lines = []
        for bid in blocks:
            u = self.bot.get_user(bid) or await self.bot.fetch_user(bid)
            lines.append(u.mention if u else str(bid))
        embed = discord.Embed(title="🚫 Blocked Users", description="\n".join(lines), color=discord.Color.red())
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(PlayerCog(bot))
