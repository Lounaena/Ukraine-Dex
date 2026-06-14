import discord
from discord.ext import commands
import os
from database import (
    get_user_ball_instances, get_ball_instance, get_last_ball,
    toggle_favorite, transfer_ball, delete_ball_instance,
    add_cosmic_dust, get_ball_rarity, count_user_balls,
    get_all_balls, get_leaderboard, get_profile, is_blocked,
    check_and_award_achievements, get_cosmic_dust, get_all_recipes, 
    find_recipe_by_ingredients, add_catch
)
from balls_data import BALLS_DIR, PLACEHOLDER_PATH, resolve_ball_image
from card_generator import generate_ball_card
from inventory_view import BallsInventoryView
from config import TEMP_DIR
# Currency Rebranding
CURRENCY = "🌻 Sunflowers"

def sell_price(rarity):
    # Balanced exponential price: 25 * 1.6^(11 - rarity)
    # Rare (1.0) -> ~2,748
    # Common (11.0) -> 25
    return int(25 * (1.6 ** (11 - rarity)))

CURRENCY = "🌻 Sunflowers"

class BallsCog(commands.Cog, name="Balls"):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_group(name="balls", invoke_without_command=True)
    async def balls(self, ctx):
        await ctx.send("Use `ua.balls list`, `ua.balls info <id>`, `ua.balls count`, `ua.balls last`, `ua.balls sell <id>`, `ua.balls give <@user> <id>`, `ua.balls favorite <id>`, `ua.balls leaderboard`, `ua.balls rarity`, `ua.balls sell_info`, `ua.balls recipes`, `ua.balls craft <id1> <id2>...`.")

    @balls.command(name="list")
    async def balls_list(self, ctx, user: discord.Member = None):
        user = user or ctx.author
        profile = get_profile(user.id)
        if profile and profile[3] == 'private' and user != ctx.author:
            await ctx.send(f"🔒 {user.display_name}'s collection is private.")
            return
        page = 0
        instances, total = get_user_ball_instances(user.id, page)
        view = BallsInventoryView(self.bot, user, page)
        # Initial state setup
        view.update_buttons(total)
        embed = view.create_embed(instances, total)
        view.message = await ctx.send(embed=embed, view=view)

    @balls.command(name="info")
    async def balls_info(self, ctx, ball_id: int):
        inst = get_ball_instance(ball_id)
        if not inst:
            await ctx.send("❌ Ball not found.")
            return
        bid, owner_id, ball_name, caught_at, is_fav, obtained_from = inst
        owner = self.bot.get_user(owner_id) or await self.bot.fetch_user(owner_id)
        
        from database import ball_exists
        exists = ball_exists(ball_name)
        title_name = f"{ball_name} (N/O)" if not exists else ball_name
        
        rarity = get_ball_rarity(ball_name)
        embed = discord.Embed(title=f"{'⭐ ' if is_fav else ''}**{title_name}**", color=discord.Color.gold())
        if obtained_from:
            giver = self.bot.get_user(obtained_from) or await self.bot.fetch_user(obtained_from)
            giver_mention = giver.mention if giver else f"<@{obtained_from}>"
            embed.description = f"obtained by trading with {giver_mention}"
            
        embed.add_field(name="Ball ID", value=f"`#{bid}`")
        embed.add_field(name="Owner", value=owner.mention if owner else str(owner_id))
        embed.add_field(name="Caught", value=caught_at[:10])
        embed.add_field(name="Rarity", value=str(rarity))
        embed.add_field(name="Status", value="Not Obtainable" if not exists else "Obtainable")
        embed.add_field(name="Sell Price", value=f"{sell_price(rarity)} {CURRENCY}")
        
        # Generate Card In-Memory
        import io
        img_path, _, _ = resolve_ball_image(ball_name)
        card_io = io.BytesIO()
        generate_ball_card(ball_name, img_path, card_io, rarity=rarity)
        card_io.seek(0)
        
        file = discord.File(card_io, filename="card.png")
        embed.set_image(url="attachment://card.png")
        
        await ctx.send(file=file, embed=embed)
        
        # Award check if needed? (optional, usually catch only)

    @balls.command(name="last")
    async def balls_last(self, ctx, user: discord.Member = None):
        user = user or ctx.author
        row = get_last_ball(user.id)
        if not row:
            await ctx.send(f"{user.display_name} hasn't caught any balls yet.")
            return
        bid, ball_name, caught_at = row
        rarity = get_ball_rarity(ball_name)
        embed = discord.Embed(title=f"Last caught by {user.display_name}", color=discord.Color.blue())
        embed.add_field(name="Ball", value=f"**{ball_name}** (`#{bid}`)")
        embed.add_field(name="Caught", value=caught_at[:10])
        embed.add_field(name="Rarity", value=str(rarity))
        await ctx.send(embed=embed)

    @balls.command(name="count")
    async def balls_count(self, ctx, user: discord.Member = None):
        user = user or ctx.author
        count = count_user_balls(user.id)
        await ctx.send(f"🇺🇦 **{user.display_name}** has **{count}** ball(s) total.")

    @balls.command(name="favorite")
    async def balls_favorite(self, ctx, ball_id: int):
        result = toggle_favorite(ball_id, ctx.author.id)
        if result is None:
            await ctx.send("❌ Ball not found or you don't own it.")
        elif result:
            await ctx.send(f"⭐ Ball `#{ball_id}` marked as favourite!")
        else:
            await ctx.send(f"Ball `#{ball_id}` removed from favourites.")

    @balls.command(name="give")
    async def balls_give(self, ctx, target: discord.Member, ball_id: int):
        if target.bot:
            await ctx.send("You can't give balls to a bot.")
            return
        if is_blocked(ctx.author.id, target.id):
            await ctx.send("❌ You are blocked by that user.")
            return
        target_profile = get_profile(target.id)
        if target_profile:
            policy = target_profile[5]
            friends = []
            from database import get_friends
            if policy == 'friends':
                friends = get_friends(target.id)
                if ctx.author.id not in friends:
                    await ctx.send(f"❌ {target.display_name} only accepts gifts from friends.")
                    return
            elif policy == 'nobody':
                await ctx.send(f"❌ {target.display_name} is not accepting gifts.")
                return
        success = transfer_ball(ball_id, ctx.author.id, target.id)
        if not success:
            await ctx.send("❌ Ball not found or you don't own it.")
            return
        inst = get_ball_instance(ball_id)
        ball_name = inst[2] if inst else "Unknown"
        await ctx.send(f"🎁 **{ctx.author.display_name}** gave **{ball_name}** (`#{ball_id}`) to {target.mention}!")
        # Award Generous achievement
        newly = check_and_award_achievements(ctx.author.id)
        if newly:
            for name, reward in newly:
                await ctx.send(f"🏆 {ctx.author.mention} earned achievement **{name}** (+{reward} {CURRENCY})!")
        try:
            await target.send(f"🎁 {ctx.author.display_name} gave you **{ball_name}** (`#{ball_id}`)!")
        except discord.Forbidden:
            pass

    @balls.command(name="sell")
    async def balls_sell(self, ctx, ball_id: int):
        ball_name = delete_ball_instance(ball_id, ctx.author.id)
        if not ball_name:
            await ctx.send("❌ Ball not found or you don't own it.")
            return
        rarity = get_ball_rarity(ball_name)
        dust = sell_price(rarity)
        add_cosmic_dust(ctx.author.id, dust)
        total = get_cosmic_dust(ctx.author.id)
        await ctx.send(f"🌻 Sold **{ball_name}** (`#{ball_id}`) for **{dust} {CURRENCY}**! You now have **{total}** {CURRENCY}.")

    @balls.command(name="sell_info")
    async def balls_sell_info(self, ctx):
        embed = discord.Embed(
            title="🌻 Selling Balls",
            description="Sell any ball you own for **Sunflowers 🌻** using `ua.balls sell <id>`.",
            color=discord.Color.yellow()
        )
        embed.add_field(name="Sell Formula", value="`floor(25 × 1.6^(11 - rarity))` Sunflowers per ball", inline=False)
        embed.add_field(name="Examples",
            value="Rarity 1.0 (Ultra Rare) → **~2,748 🌻**\nRarity 6.0 (Rare) → **~262 🌻**\nRarity 11.0 (Common) → **25 🌻**", inline=False)
        embed.add_field(name="Note", value="Selling is permanent. Use `ua.balls info <id>` to check before selling.", inline=False)
        await ctx.send(embed=embed)

    @balls.command(name="rarity")
    async def balls_rarity(self, ctx):
        from database import get_global_spawn_modifier
        all_balls = get_all_balls()
        S = get_global_spawn_modifier()
        W = sum(b[1] for b in all_balls)
        items = []
        for name, rarity, _ in sorted(all_balls, key=lambda x: x[1]):
            P = (rarity / W) * S
            items.append(f"**{name}** — Rarity: `{rarity}` · Spawn: `{P*100:.3f}%`")
        page_size = 10
        pages = [items[i:i+page_size] for i in range(0, len(items), page_size)]
        from views import PaginationView

        class RatesView(PaginationView):
            def create_embed(self_inner):
                embed = discord.Embed(
                    title="🎲 Ball Spawn Rates",
                    description="\n".join(self_inner.pages[self_inner.current_page]),
                    color=discord.Color.gold()
                )
                embed.set_footer(text=f"P = (wᵢ/W) × S  •  Page {self_inner.current_page+1}/{len(self_inner.pages)}")
                return embed

        view = RatesView(pages, ctx.author, "Rates", 0, len(all_balls), 0)
        await view.send(ctx)

    @balls.command(name="leaderboard")
    async def balls_leaderboard(self, ctx):
        rows = get_leaderboard(10)
        if not rows:
            await ctx.send("No catches recorded yet.")
            return
        lines = []
        for i, (user_id, cnt) in enumerate(rows, 1):
            user = self.bot.get_user(user_id) or await self.bot.fetch_user(user_id)
            name = user.display_name if user else str(user_id)
            lines.append(f"**{i}.** {name} — {cnt} balls")
        embed = discord.Embed(title="🏆 UkraineDex Leaderboard", description="\n".join(lines), color=discord.Color.gold())
        await ctx.send(embed=embed)

    @balls.command(name="recipes")
    async def balls_recipes(self, ctx):
        """Show all available crafting recipes."""
        recipes = get_all_recipes()
        if not recipes:
            await ctx.send("No recipes have been added yet.")
            return
        
        lines = []
        for rid, res, ing, cost in recipes:
            lines.append(f"**{res}** ← {ing} ({cost} 🌻)")
        
        embed = discord.Embed(
            title="⚗️ Crafting Recipes",
            description="\n".join(lines),
            color=discord.Color.blue()
        )
        await ctx.send(embed=embed)

    @balls.command(name="craft")
    async def balls_craft(self, ctx, ball_ids: str):
        """Combine multiple balls into a specific result based on a recipe."""
        try:
            ball_ids = [int(x.strip()) for x in ball_ids.split() if x.strip()]
        except ValueError:
            await ctx.send("❌ Please provide valid ball IDs separated by spaces. e.g. `ua.balls craft 12 15 19`")
            return

        if not ball_ids or len(ball_ids) < 2:
            await ctx.send("❌ Please provide at least 2 ball IDs to craft. e.g. `ua.balls craft 12 15 19`")
            return

        ingredients = []
        for bid in ball_ids:
            inst = get_ball_instance(bid)
            if not inst or inst[1] != ctx.author.id:
                await ctx.send(f"❌ Ball `#{bid}` not found or you don't own it.")
                return
            ingredients.append(inst[2])

        recipe = find_recipe_by_ingredients(ingredients)
        if recipe:
            result_name, sunflower_cost = recipe
            
            # Check sunflower cost
            user_dust = get_cosmic_dust(ctx.author.id)
            if user_dust < sunflower_cost:
                await ctx.send(f"❌ You need **{sunflower_cost} {CURRENCY}** to craft this, but you only have **{user_dust}**.")
                return

            # Success! Consume ingredients
            for bid in ball_ids:
                delete_ball_instance(bid, ctx.author.id)
            
            if sunflower_cost > 0:
                from database import add_cosmic_dust
                add_cosmic_dust(ctx.author.id, -sunflower_cost)

            is_new, inst_id = add_catch(ctx.author.id, result_name)
            new_str = " (New!)" if is_new else ""
            
            await ctx.send(f"⚗️ You crafted **{', '.join(ingredients)}** ➔ **{result_name}**{new_str}! (`#{inst_id}`)")
        
        elif len(ball_ids) >= 3:
            # Fallback: Random weighted craft
            import random
            for bid in ball_ids:
                delete_ball_instance(bid, ctx.author.id)
            
            all_balls = get_all_balls()
            ball_names = [b[0] for b in all_balls]
            # Use standard rarity weights (consistent with spawning)
            weights = [b[1] for b in all_balls]
            
            result_name = random.choices(ball_names, weights=weights, k=1)[0]
            is_new, inst_id = add_catch(ctx.author.id, result_name)
            new_str = " (New!)" if is_new else ""
            
            await ctx.send(f"⚗️ No recipe found, so you performed a random craft:\n**{', '.join(ingredients)}** ➔ **{result_name}**{new_str}! (`#{inst_id}`)")
        
        else:
            await ctx.send("❌ No recipe found for these ingredients. Provide at least 3 balls for a random craft.")
            return

        newly = check_and_award_achievements(ctx.author.id)
        for name, reward in newly:
            await ctx.send(f"🏆 {ctx.author.mention} earned **{name}** (+{reward} {CURRENCY})!")


async def setup(bot):
    await bot.add_cog(BallsCog(bot))
