import discord
from discord.ext import commands
from database import (
    get_active_trade, create_trade, add_trade_item, remove_trade_item,
    get_trade_items, complete_trade, cancel_trade, get_trade_history,
    get_ball_instance, is_blocked, get_profile, check_and_award_achievements
)


class TradeCog(commands.Cog, name="Trade"):
    def __init__(self, bot):
        self.bot = bot
        # pending confirmations: trade_id -> set of user_ids who confirmed
        self._confirmations = {}

    @commands.hybrid_group(name="trade", invoke_without_command=True)
    async def trade(self, ctx):
        await ctx.send("Commands: `ua.trade begin <@user>`, `ua.trade add <id>`, `ua.trade bulk add <id> [id...]`, "
                       "`ua.trade remove <id>`, `ua.trade view`, `ua.trade cancel`, `ua.trade history`")

    @trade.command(name="begin")
    async def trade_begin(self, ctx, target: discord.Member):
        if target.bot or target == ctx.author:
            await ctx.send("Invalid trade target.")
            return
        if is_blocked(ctx.author.id, target.id):
            await ctx.send("❌ You are blocked by that user.")
            return
        if get_active_trade(ctx.author.id):
            await ctx.send("❌ You already have an active trade. Cancel it first with `ua.trade cancel`.")
            return
        if get_active_trade(target.id):
            await ctx.send(f"❌ {target.display_name} already has an active trade.")
            return
        trade_id = create_trade(ctx.author.id, target.id)
        await ctx.send(
            f"🤝 Trade **#{trade_id}** started between {ctx.author.mention} and {target.mention}!\n"
            f"Use `ua.trade add <ball_id>` to add balls, then both players confirm with `ua.trade confirm`."
        )

    @trade.command(name="add")
    async def trade_add(self, ctx, ball_id: int):
        trade = get_active_trade(ctx.author.id)
        if not trade:
            await ctx.send("❌ No active trade. Start one with `ua.trade begin <@user>`.")
            return
        trade_id = trade[0]
        inst = get_ball_instance(ball_id)
        if not inst or inst[1] != ctx.author.id:
            await ctx.send(f"❌ Ball `#{ball_id}` not found or you don't own it.")
            return
        ok = add_trade_item(trade_id, ctx.author.id, ball_id)
        if not ok:
            await ctx.send(f"❌ Ball `#{ball_id}` is already in this trade.")
            return
        await ctx.send(f"➕ Added **{inst[2]}** (`#{ball_id}`) to trade **#{trade_id}**.")

    @trade.group(name="bulk", invoke_without_command=True)
    async def trade_bulk(self, ctx):
        await ctx.send("Usage: `ua.trade bulk add <id1> <id2> ...`")

    @trade_bulk.command(name="add")
    async def trade_bulk_add(self, ctx, ball_ids: str):
        try:
            ball_ids = [int(x.strip()) for x in ball_ids.split() if x.strip()]
        except ValueError:
            await ctx.send("❌ Please provide valid ball IDs separated by spaces.")
            return

        trade = get_active_trade(ctx.author.id)
        if not trade:
            await ctx.send("❌ No active trade.")
            return
        trade_id = trade[0]
        added, skipped = [], []
        for ball_id in ball_ids:
            inst = get_ball_instance(ball_id)
            if not inst or inst[1] != ctx.author.id:
                skipped.append(ball_id)
                continue
            ok = add_trade_item(trade_id, ctx.author.id, ball_id)
            if ok:
                added.append(f"**{inst[2]}** (`#{ball_id}`)")
            else:
                skipped.append(ball_id)
        msg = ""
        if added:
            msg += f"➕ Added {len(added)} ball(s): {', '.join(added)}\n"
        if skipped:
            msg += f"⚠️ Skipped IDs (not owned or already added): {skipped}"
        await ctx.send(msg or "Nothing to add.")

    @trade.command(name="remove")
    async def trade_remove(self, ctx, ball_id: int):
        trade = get_active_trade(ctx.author.id)
        if not trade:
            await ctx.send("❌ No active trade.")
            return
        remove_trade_item(trade[0], ctx.author.id, ball_id)
        await ctx.send(f"➖ Removed ball `#{ball_id}` from the trade.")

    @trade.command(name="view")
    async def trade_view(self, ctx):
        trade = get_active_trade(ctx.author.id)
        if not trade:
            await ctx.send("❌ No active trade.")
            return
        trade_id, initiator_id, receiver_id, status = trade
        items = get_trade_items(trade_id)
        initiator = self.bot.get_user(initiator_id) or await self.bot.fetch_user(initiator_id)
        receiver = self.bot.get_user(receiver_id) or await self.bot.fetch_user(receiver_id)
        initiator_items = [f"**{bname}** (`#{bid}`)" for oid, bid, bname in items if oid == initiator_id]
        receiver_items  = [f"**{bname}** (`#{bid}`)" for oid, bid, bname in items if oid == receiver_id]
        embed = discord.Embed(title=f"🔄 Trade #{trade_id}", color=discord.Color.orange())
        embed.add_field(name=f"{initiator.display_name} offers",
                        value="\n".join(initiator_items) or "*(nothing yet)*", inline=True)
        embed.add_field(name=f"{receiver.display_name} offers",
                        value="\n".join(receiver_items) or "*(nothing yet)*", inline=True)
        confirmed = self._confirmations.get(trade_id, set())
        embed.set_footer(text=f"Confirmed: {len(confirmed)}/2 — use `ua.trade confirm` to accept")
        await ctx.send(embed=embed)

    @trade.command(name="confirm")
    async def trade_confirm(self, ctx):
        trade = get_active_trade(ctx.author.id)
        if not trade:
            await ctx.send("❌ No active trade.")
            return
        trade_id, initiator_id, receiver_id, _ = trade
        if ctx.author.id not in (initiator_id, receiver_id):
            await ctx.send("❌ You are not part of this trade.")
            return
        if trade_id not in self._confirmations:
            self._confirmations[trade_id] = set()
        self._confirmations[trade_id].add(ctx.author.id)
        if {initiator_id, receiver_id}.issubset(self._confirmations[trade_id]):
            ok = complete_trade(trade_id)
            del self._confirmations[trade_id]
            if ok:
                await ctx.send(f"✅ Trade **#{trade_id}** completed!")
                for uid in (initiator_id, receiver_id):
                    newly = check_and_award_achievements(uid)
                    for name, reward in newly:
                        user = self.bot.get_user(uid)
                        mention = user.mention if user else str(uid)
                        await ctx.send(f"🏆 {mention} earned **{name}** (+{reward} 🌌)!")
            else:
                await ctx.send("❌ Trade failed. Please try again.")
        else:
            other_id = receiver_id if ctx.author.id == initiator_id else initiator_id
            other = self.bot.get_user(other_id)
            await ctx.send(f"✅ {ctx.author.display_name} confirmed! Waiting for {other.display_name if other else 'the other user'} to `ua.trade confirm`.")

    @trade.command(name="cancel")
    async def trade_cancel(self, ctx):
        trade = get_active_trade(ctx.author.id)
        if not trade:
            await ctx.send("❌ No active trade.")
            return
        cancel_trade(trade[0])
        self._confirmations.pop(trade[0], None)
        await ctx.send(f"❌ Trade **#{trade[0]}** cancelled.")

    @trade.command(name="history")
    async def trade_history(self, ctx, user: discord.Member = None):
        user = user or ctx.author
        rows = get_trade_history(user.id)
        if not rows:
            await ctx.send(f"{user.display_name} has no completed trades.")
            return
        lines = []
        for tid, init_id, recv_id, status, created in rows:
            init = self.bot.get_user(init_id)
            recv = self.bot.get_user(recv_id)
            init_name = init.display_name if init else str(init_id)
            recv_name = recv.display_name if recv else str(recv_id)
            icon = "✅" if status == "completed" else "❌"
            lines.append(f"{icon} **#{tid}** {init_name} ↔ {recv_name} — {created[:10]}")
        embed = discord.Embed(title=f"📜 {user.display_name}'s Trade History",
                              description="\n".join(lines), color=discord.Color.blue())
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(TradeCog(bot))
