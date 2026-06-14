import discord
from discord.ext import commands
from database import (
    get_all_achievements, get_user_achievement_ids, check_and_award_achievements,
    create_achievement
)

ADMIN_IDS = [1271457315526021141, 1283436444161151019]


class AchievementsCog(commands.Cog, name="Achievements"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="achievements", invoke_without_command=True)
    async def achievements(self, ctx):
        await ctx.send("Commands: `ua.achievements list`, `ua.achievements check`, `ua.achievements rewards list`, `ua.achievements rewards` (admin)")

    @achievements.command(name="list")
    async def achievements_list(self, ctx, user: discord.Member = None):
        user = user or ctx.author
        all_achv = get_all_achievements()
        earned = get_user_achievement_ids(user.id)
        lines = []
        for aid, name, desc, reward in all_achv:
            icon = "✅" if aid in earned else "❌"
            lines.append(f"{icon} **{name}** — {desc} *(+{reward} 🌻 Sunflowers)*")
        embed = discord.Embed(
            title=f"🏆 {user.display_name}'s Achievements",
            description="\n".join(lines),
            color=discord.Color.gold()
        )
        earned_count = len(earned)
        embed.set_footer(text=f"{earned_count}/{len(all_achv)} achievements earned")
        await ctx.send(embed=embed)

    @achievements.command(name="check")
    async def achievements_check(self, ctx):
        newly = check_and_award_achievements(ctx.author.id)
        if not newly:
            await ctx.send("✅ No new achievements to award — you're up to date!")
            return
        lines = [f"🏆 **{name}** (+{reward} 🌻 Sunflowers)" for name, reward in newly]
        embed = discord.Embed(
            title="🎉 New Achievements Unlocked!",
            description="\n".join(lines),
            color=discord.Color.gold()
        )
        await ctx.send(embed=embed)

    @achievements.group(name="rewards", invoke_without_command=True)
    async def rewards(self, ctx):
        if ctx.author.id not in ADMIN_IDS:
            await ctx.send("❌ Admin only.")
            return
        await ctx.send("Commands: `ua.achievements rewards list`, `ua.achievements rewards create <name>|<description>|<dust>`")

    @rewards.command(name="list")
    async def rewards_list(self, ctx):
        all_achv = get_all_achievements()
        lines = [f"`#{aid}` **{name}** — {reward} 🌻 Sunflowers\n*{desc}*" for aid, name, desc, reward in all_achv]
        embed = discord.Embed(
            title="🏆 All Achievement Rewards",
            description="\n\n".join(lines),
            color=discord.Color.gold()
        )
        await ctx.send(embed=embed)

    @rewards.command(name="create")
    async def rewards_create(self, ctx, *, args: str):
        if ctx.author.id not in ADMIN_IDS:
            await ctx.send("❌ Admin only.")
            return
        parts = [p.strip() for p in args.split("|")]
        if len(parts) != 3:
            await ctx.send("Usage: `ua.achievements rewards create Name|Description|DustAmount`")
            return
        name, desc, dust_str = parts
        try:
            dust = int(dust_str)
        except ValueError:
            await ctx.send("❌ Sunflower amount must be an integer.")
            return
        create_achievement(name, desc, dust)
        await ctx.send(f"✅ Created achievement **{name}** with reward **{dust} 🌻 Sunflowers**.")


async def setup(bot):
    await bot.add_cog(AchievementsCog(bot))
