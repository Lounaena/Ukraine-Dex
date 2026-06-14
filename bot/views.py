import discord
import time
import asyncio
import os
from database import (
    add_catch, create_ball, mark_ball_art, ball_exists, set_global_spawn_modifier, 
    get_all_balls, add_recipe, get_all_recipes, delete_recipe, update_ball_rarity,
    delete_ball_type, get_ball_data, rebuild_ball_type
)
from balls_data import BALLS_DIR, PLACEHOLDER_PATH, resolve_ball_image

class SummonBallModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Summon a Ball")
        self.name_input = discord.ui.TextInput(label="Ball Name", placeholder="e.g. Kyiv", required=True)
        self.add_item(self.name_input)

    async def on_submit(self, interaction: discord.Interaction):
        ball_name = self.name_input.value.strip()
        
        # Determine image path using priority lookup
        image_path, needs_art, is_placeholder = resolve_ball_image(ball_name)
        
        # Fetch catch_chance for this ball from DB
        import random
        from database import get_all_balls as _gab
        ball_catch_chance = 1.0
        for bname, _r, bc in _gab():
            if bname.lower() == ball_name.lower():
                ball_catch_chance = bc
                break

        view = CatchView(ball_name, needs_art, ball_catch_chance)
        
        # Prepare embed
        description = "Use the button below to catch it!"
        if is_placeholder:
            # Scramble and remove letters (same logic as in main.py)
            import random
            name_chars = list(ball_name.replace(" ", ""))
            random.shuffle(name_chars)
            missing_count = random.randint(1, min(3, len(name_chars) - 1))
            remaining_chars = name_chars[:-missing_count]
            hint = "".join(remaining_chars)
            description += f"\n\n*This ball currently has no art submitted, so a hint is provided to help you catch it!*"
            description += f"\n**Hint (Scrambled):** `{hint}`\n({missing_count} letters are missing!)"

        file = discord.File(image_path, filename="ball.png")
        embed = discord.Embed(
            title="A wild UkraineBall appeared!",
            description=description,
            color=discord.Color.gold()
        )
        embed.set_image(url="attachment://ball.png")
        
        msg = await interaction.channel.send(file=file, embed=embed, view=view)
        view.message = msg
        await interaction.response.send_message(f"Summoned **{ball_name}**!", ephemeral=True)

class CreateBallArtView(discord.ui.View):
    """Shown after a ball is created — lets admin optionally upload art."""
    def __init__(self, bot, ball_name):
        super().__init__(timeout=120)
        self.bot = bot
        self.ball_name = ball_name

    @discord.ui.button(label="Upload Art", style=discord.ButtonStyle.success)
    async def upload_art(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(
            f"Please send the image for **{self.ball_name}** now. You have 60 seconds.", ephemeral=True
        )

        def check(m):
            return m.author.id == interaction.user.id and m.attachments

        try:
            msg = await self.bot.wait_for('message', check=check, timeout=60)
            attachment = msg.attachments[0]
            if not attachment.filename.lower().endswith(('.png', '.jpg', '.jpeg')):
                await interaction.followup.send("Invalid file type! Please upload a PNG or JPG.", ephemeral=True)
                return

            path = os.path.join(BALLS_DIR, f"{self.ball_name}.png")
            await attachment.save(path)
            mark_ball_art(self.ball_name, True)

            try:
                await msg.delete()
            except:
                pass

            button.disabled = True
            await interaction.edit_original_response(content=f"✅ Art saved for **{self.ball_name}**!", view=self)
        except asyncio.TimeoutError:
            await interaction.followup.send("❌ Timed out waiting for image upload.", ephemeral=True)

    @discord.ui.button(label="Skip", style=discord.ButtonStyle.secondary)
    async def skip(self, interaction: discord.Interaction, button: discord.ui.Button):
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(content="Ball created without art. It will use the placeholder.", view=self)
        self.stop()


class CreateBallModal(discord.ui.Modal):
    def __init__(self, bot):
        super().__init__(title="Create a New Ball")
        self.bot = bot

        self.name_input = discord.ui.TextInput(
            label="Ball Name",
            placeholder="e.g. Andromeda Galaxy",
            required=True,
            max_length=100
        )
        self.rarity_input = discord.ui.TextInput(
            label="Rarity (higher = more common)",
            placeholder="e.g. 5.0  (Ukraine balls = 10.0)",
            required=True,
            max_length=10
        )
        self.synonyms_input = discord.ui.TextInput(
            label="Synonyms (Optional, comma-separated)",
            placeholder="e.g. Dnipro, Ekaterinoslav",
            required=False,
            max_length=200
        )
        self.add_item(self.name_input)
        self.add_item(self.rarity_input)
        self.add_item(self.synonyms_input)

    async def on_submit(self, interaction: discord.Interaction):
        name = self.name_input.value.strip()

        # Validate rarity
        try:
            rarity = float(self.rarity_input.value.strip())
            if rarity <= 0:
                raise ValueError
        except ValueError:
            await interaction.response.send_message(
                "❌ Invalid rarity! Please enter a positive number (e.g. `5.0`).", ephemeral=True
            )
            return

        if ball_exists(name):
            await interaction.response.send_message(
                f"❌ A ball named **{name}** already exists!", ephemeral=True
            )
            return

        synonyms = self.synonyms_input.value.strip()
        create_ball(name, rarity, synonyms=synonyms)

        art_view = CreateBallArtView(self.bot, name)
        await interaction.response.send_message(
            f"✅ Created **{name}** with rarity `{rarity}`!\n\nWould you like to upload art for it now?",
            view=art_view,
            ephemeral=True
        )


class SetSpawnModifierModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Set Global Spawn Modifier (S)")
        self.value_input = discord.ui.TextInput(
            label="Spawn Modifier S (0.0–1.0)",
            placeholder="e.g. 1.0 = always spawn, 0.5 = 50% chance",
            required=True,
            max_length=6
        )
        self.add_item(self.value_input)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            s = float(self.value_input.value.strip())
            if not 0.0 < s <= 1.0:
                raise ValueError
        except ValueError:
            await interaction.response.send_message(
                "❌ Invalid value! Enter a number between 0.01 and 1.0.", ephemeral=True
            )
            return

        set_global_spawn_modifier(s)
        await interaction.response.send_message(
            f"✅ Global spawn modifier **S** set to `{s}` ({s*100:.0f}% of triggered spawns will fire).",
            ephemeral=True
        )


class AdminArtModal(discord.ui.Modal):
    def __init__(self, bot):
        super().__init__(title="Submit Ball Art")
        self.bot = bot
        self.name_input = discord.ui.TextInput(label="Ball Name", placeholder="e.g. Kyiv", required=True)
        self.add_item(self.name_input)

    async def on_submit(self, interaction: discord.Interaction):
        ball_name = self.name_input.value.strip()
        await interaction.response.send_message(f"Okay! Please upload the image for **{ball_name}** now. You have 60 seconds.", ephemeral=True)
        
        def check(m):
            return m.author.id == interaction.user.id and m.attachments
            
        try:
            msg = await self.bot.wait_for('message', check=check, timeout=60)
            attachment = msg.attachments[0]
            if not attachment.filename.lower().endswith(('.png', '.jpg', '.jpeg')):
                 await interaction.followup.send("Invalid file type! Please upload a PNG or JPG.", ephemeral=True)
                 return
            
            # Save the file
            path = os.path.join(BALLS_DIR, f"{ball_name}.png")
            await attachment.save(path)
            
            # Try to delete the user's message to keep it clean (if bot has permissions)
            try:
                await msg.delete()
            except:
                pass
                
            await interaction.followup.send(f"✅ Success! Saved **{ball_name}.png** to the Balls directory.", ephemeral=True)
        except asyncio.TimeoutError:
            await interaction.followup.send("❌ Timed out waiting for image upload.", ephemeral=True)

class CreateRecipeModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Create Crafting Recipe")
        self.result_input = discord.ui.TextInput(
            label="Result Ball Name",
            placeholder="e.g. Northern Ukraine Hero Ball",
            required=True
        )
        self.ingredients_input = discord.ui.TextInput(
            label="Ingredients (Comma-separated)",
            placeholder="e.g. Kyiv, Kyiv Oblast, Chernihiv",
            required=True,
            style=discord.TextStyle.paragraph
        )
        self.cost_input = discord.ui.TextInput(
            label="Sunflower Cost",
            default="0",
            required=True
        )
        self.add_item(self.result_input)
        self.add_item(self.ingredients_input)
        self.add_item(self.cost_input)

    async def on_submit(self, interaction: discord.Interaction):
        result = self.result_input.value.strip()
        ingredients = [i.strip() for i in self.ingredients_input.value.split(",") if i.strip()]
        
        try:
            cost = int(self.cost_input.value.strip())
        except ValueError:
            await interaction.response.send_message("❌ Cost must be a number.", ephemeral=True)
            return

        if len(ingredients) < 2:
            await interaction.response.send_message("❌ Need at least 2 ingredients.", ephemeral=True)
            return

        add_recipe(result, ingredients, cost)
        await interaction.response.send_message(
            f"✅ Recipe created: **{', '.join(ingredients)}** ➔ **{result}** ({cost} 🌻)",
            ephemeral=True
        )

class UpdateRarityModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Change Ball Rarity")
        
        self.name_input = discord.ui.TextInput(
            label="Ball Name(s) - separate with commas",
            placeholder="e.g. Kyiv, Odessa, Lviv",
            required=True
        )
        self.rarity_input = discord.ui.TextInput(
            label="New Rarity (number or comma-separated list)",
            placeholder="e.g. 10.0 OR 10.0, 5.5, 12.0",
            required=True
        )
        
        self.add_item(self.name_input)
        self.add_item(self.rarity_input)

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        raw_names = self.name_input.value
        raw_rarities = self.rarity_input.value

        names_list = [n.strip() for n in raw_names.split(",") if n.strip()]
        
        try:
            rarities_list = [float(r.strip()) for r in raw_rarities.split(",") if r.strip()]
        except ValueError:
            await interaction.followup.send("❌ Invalid rarity format! Must be a number or list of numbers.", ephemeral=True)
            return

        if len(rarities_list) == 1:
            rarities_list = rarities_list * len(names_list)
        elif len(names_list) != len(rarities_list):
            await interaction.followup.send(
                f":x: Mismatch error! You provided {len(names_list)} balls but {len(rarities_list)} rarities.", 
                ephemeral=True
            )
            return

        success_count = 0
        failed_balls = []

        for name, rarity in zip(names_list, rarities_list):
            if ball_exists(name):
                update_ball_rarity(name, rarity)
                success_count += 1
            else:
                failed_balls.append(name)

        response_msg = f" Successfully updated {success_count} ball(s)!"
        if failed_balls:
            response_msg += f"\n:x:Failed to find: {', '.join(failed_balls)}"

        await interaction.followup.send(response_msg, ephemeral=True)

class RemoveBallModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Remove a Ball")
        self.name_input = discord.ui.TextInput(
            label="Ball Name to Remove",
            placeholder="e.g. Kyiv",
            required=True
        )
        self.confirm_input = discord.ui.TextInput(
            label="Type 'DELETE' to confirm",
            placeholder="DELETE",
            required=True
        )
        self.add_item(self.name_input)
        self.add_item(self.confirm_input)

    async def on_submit(self, interaction: discord.Interaction):
        name = self.name_input.value.strip()
        confirm = self.confirm_input.value.strip()

        if confirm != "DELETE":
            await interaction.response.send_message("❌ Confirmation failed. Type 'DELETE' exactly.", ephemeral=True)
            return

        if not ball_exists(name):
            await interaction.response.send_message(f"❌ Ball **{name}** not found!", ephemeral=True)
            return

        delete_ball_type(name)
        await interaction.response.send_message(f"✅ Successfully removed **{name}** from the bot.", ephemeral=True)

class RebuildBallModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Rebuild (Replace) a Ball")
        self.old_name = discord.ui.TextInput(
            label="Old Ball Name",
            placeholder="e.g. Dnipro",
            required=True
        )
        self.new_name = discord.ui.TextInput(
            label="New Ball Name",
            placeholder="e.g. Dnipro",
            required=True
        )
        self.new_rarity = discord.ui.TextInput(
            label="New Rarity",
            placeholder="e.g. 10.0",
            required=True
        )
        self.new_synonyms = discord.ui.TextInput(
            label="New Synonyms (Optional)",
            placeholder="e.g. Dnipro",
            required=False
        )
        self.add_item(self.old_name)
        self.add_item(self.new_name)
        self.add_item(self.new_rarity)
        self.add_item(self.new_synonyms)

    async def on_submit(self, interaction: discord.Interaction):
        old = self.old_name.value.strip()
        new = self.new_name.value.strip()
        try:
            rarity = float(self.new_rarity.value.strip())
        except ValueError:
            await interaction.response.send_message("❌ Rarity must be a number.", ephemeral=True)
            return
        syns = self.new_synonyms.value.strip()

        if not ball_exists(old):
            await interaction.response.send_message(f"❌ Ball **{old}** not found!", ephemeral=True)
            return

        rebuild_ball_type(old, new, rarity, syns)
        await interaction.response.send_message(
            f"✅ Rebuilt **{old}** into **{new}**! All user instances have been converted.",
            ephemeral=True
        )

class AdminView(discord.ui.View):
    def __init__(self, bot, admin_id):
        super().__init__(timeout=300)
        self.bot = bot
        self.admin_id = admin_id
        self.page = 1
        self.message = None
        self.update_buttons()

    async def send(self, ctx):
        embed = self.create_embed(ctx.guild.id)
        self.message = await ctx.send(embed=embed, view=self)

    async def update_view(self, interaction: discord.Interaction):
        embed = self.create_embed(interaction.guild.id)
        self.update_buttons()
        await interaction.response.edit_message(embed=embed, view=self)

    def create_embed(self, guild_id):
        if self.page == 3:
            from database import get_art_stats
            art = get_art_stats()
            embed = discord.Embed(title="🎨 Art Asset Audit", color=discord.Color.blue())
            
            ball_list = ", ".join(art['balls']) or "None"
            flag_list = ", ".join(art['flags']) or "None"
            place_list = ", ".join(art['placeholders']) or "None"
            
            embed.add_field(name=f"✅ Finished Balls ({len(art['balls'])})", value=ball_list[:1024], inline=False)
            embed.add_field(name=f"🚩 Flags Only ({len(art['flags'])})", value=flag_list[:1024], inline=False)
            embed.add_field(name=f"❓ Placeholders ({len(art['placeholders'])})", value=place_list[:1024], inline=False)
            
            embed.set_footer(text=f"Page {self.page}/3 • Admin ID: {self.admin_id}")
            return embed

        from database import (
            is_spawning_enabled, get_designated_channel, get_global_spawn_modifier,
            get_admin_stats
        )
        
        stats = get_admin_stats()
        status = "ENABLED" if is_spawning_enabled(guild_id) else "DISABLED"
        channel_id = get_designated_channel(guild_id)
        channel_mention = f"<#{channel_id}>" if channel_id else "None"
        S = get_global_spawn_modifier()
        
        embed = discord.Embed(title="🛠️ UkraineDex Admin Panel", color=discord.Color.red())
        
        # Guild-Specific Stats
        embed.add_field(name="Spawning", value=f"`{status}`", inline=True)
        embed.add_field(name="Channel", value=channel_mention, inline=True)
        embed.add_field(name="Global S Modifier", value=f"`{S:.2f}`", inline=True)
        
        # Global Bot Stats
        embed.add_field(name="Total Ball Types", value=f"`{stats['types']}`", inline=True)
        embed.add_field(name="Total Instances", value=f"`{stats['instances']}`", inline=True)
        embed.add_field(name="Total Players", value=f"`{stats['players']}`", inline=True)
        embed.add_field(name="Total Sunflowers", value=f"`{int(stats['sunflowers'])} 🌻`", inline=True)
        embed.add_field(name="Total Recipes", value=f"`{stats['recipes']}`", inline=True)
        embed.add_field(name="Bot Latency", value=f"`{round(self.bot.latency * 1000)}ms`", inline=True)
        
        # Art Stats
        from database import get_art_stats
        art = get_art_stats()
        embed.add_field(name="🎨 Art Audit", value=f"✅ **Balls**: `{len(art['balls'])}` | 🚩 **Flags**: `{len(art['flags'])}` | ❓ **Placeholders**: `{len(art['placeholders'])}`", inline=False)
        
        embed.set_footer(text=f"Page {self.page}/3 • Admin ID: {self.admin_id}")
        return embed

    def update_buttons(self):
        self.clear_items()
        if self.page == 1:
            # Page 1 Buttons
            btn_art = discord.ui.Button(label="Submit Ball Art", style=discord.ButtonStyle.success)
            btn_art.callback = self.submit_art_callback
            
            btn_summon = discord.ui.Button(label="Summon Ball", style=discord.ButtonStyle.primary)
            btn_summon.callback = self.summon_ball_callback
            
            btn_create = discord.ui.Button(label="Create a Ball", style=discord.ButtonStyle.success)
            btn_create.callback = self.create_ball_callback
            
            btn_spawn = discord.ui.Button(label="Set Spawn Rate (S)", style=discord.ButtonStyle.danger)
            btn_spawn.callback = self.set_spawn_callback
            
            btn_recipe = discord.ui.Button(label="Manage Recipes", style=discord.ButtonStyle.secondary)
            btn_recipe.callback = self.manage_recipes_callback
            
            self.add_item(btn_art)
            self.add_item(btn_summon)
            self.add_item(btn_create)
            self.add_item(btn_spawn)
            self.add_item(btn_recipe)
            
            btn_next = discord.ui.Button(label="Next ⮕", style=discord.ButtonStyle.gray)
            btn_next.callback = self.next_page
            self.add_item(btn_next)
            
        elif self.page == 2:
            # Page 2 Buttons
            btn_rarity = discord.ui.Button(label="Change Rarity", style=discord.ButtonStyle.primary)
            btn_rarity.callback = self.change_rarity_callback
            
            btn_rebuild = discord.ui.Button(label="Rebuild Ball", style=discord.ButtonStyle.success)
            btn_rebuild.callback = self.rebuild_ball_callback

            btn_remove = discord.ui.Button(label="Remove Ball", style=discord.ButtonStyle.danger)
            btn_remove.callback = self.remove_ball_callback
            
            self.add_item(btn_rarity)
            self.add_item(btn_rebuild)
            self.add_item(btn_remove)
            
            btn_prev = discord.ui.Button(label="⬅ Prev", style=discord.ButtonStyle.gray)
            btn_prev.callback = self.prev_page
            self.add_item(btn_prev)

            btn_next = discord.ui.Button(label="Next ⮕", style=discord.ButtonStyle.gray)
            btn_next.callback = self.next_page
            self.add_item(btn_next)
            
        elif self.page == 3:
            # Page 3: Art Audit
            btn_prev = discord.ui.Button(label="⬅ Back", style=discord.ButtonStyle.gray)
            btn_prev.callback = self.prev_page
            self.add_item(btn_prev)
            
            btn_back = discord.ui.Button(label="⬅ Back", style=discord.ButtonStyle.gray)
            btn_back.callback = self.prev_page
            self.add_item(btn_back)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.admin_id:
            await interaction.response.send_message("❌ This menu is for admins only!", ephemeral=True)
            return False
        return True

    async def next_page(self, interaction: discord.Interaction):
        if self.page < 3:
            self.page += 1
        await self.update_view(interaction)

    async def prev_page(self, interaction: discord.Interaction):
        if interaction.user.id != self.admin_id:
            return await interaction.response.send_message("No permission.", ephemeral=True)
        if self.page > 1:
            self.page -= 1
        await self.update_view(interaction)

    async def submit_art_callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(AdminArtModal(self.bot))

    async def summon_ball_callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(SummonBallModal())

    async def create_ball_callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(CreateBallModal(self.bot))

    async def set_spawn_callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(SetSpawnModifierModal())

    async def manage_recipes_callback(self, interaction: discord.Interaction):
        recipes = get_all_recipes()
        if not recipes:
            await interaction.response.send_modal(CreateRecipeModal())
            return
        lines = [f"`#{rid}` **{res}** ← {ing} ({cost} 🌻)" for rid, res, ing, cost in recipes]
        embed = discord.Embed(title="⚗️ Crafting Recipes", description="\n".join(lines), color=discord.Color.blue())
        
        class RecipeManageView(discord.ui.View):
            def __init__(self, admin_id):
                super().__init__(timeout=60)
                self.admin_id = admin_id
            @discord.ui.button(label="Add Recipe", style=discord.ButtonStyle.success)
            async def add_r(self, i: discord.Interaction, b: discord.ui.Button):
                await i.response.send_modal(CreateRecipeModal())
        await interaction.response.send_message(embed=embed, view=RecipeManageView(self.admin_id), ephemeral=True)

    async def change_rarity_callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(UpdateRarityModal())

    async def remove_ball_callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(RemoveBallModal())

    async def rebuild_ball_callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(RebuildBallModal())

class CatchModal(discord.ui.Modal):
    def __init__(self, ball_name, spawn_time, parent_view):
        super().__init__(title="Catching UkraineBall!")
        self.ball_name = ball_name
        self.spawn_time = spawn_time
        self.parent_view = parent_view
        
        self.guess = discord.ui.TextInput(
            label="What is the name of this ball?",
            placeholder="Enter name here...",
            required=True
        )
        self.add_item(self.guess)

    async def on_submit(self, interaction: discord.Interaction):
        user_guess = self.guess.value.strip().lower()
        base_name = self.ball_name[6:] if self.ball_name.startswith("Shiny ") else self.ball_name
        actual_name = base_name.lower()
        
        # Check primary name and synonyms
        _, _, syn_str = get_ball_data(base_name)
        synonyms = [s.strip().lower() for s in syn_str.split(",") if s.strip()]
        
        is_match = False
        # Check main name
        if (actual_name in user_guess or user_guess in actual_name) and len(user_guess) >= 3:
            is_match = True
        else:
            # Check synonyms
            for s in synonyms:
                if (s in user_guess or user_guess in s) and len(user_guess) >= 3:
                    is_match = True
                    break

        if is_match:
            if self.parent_view.is_caught:
                await interaction.response.send_message("Someone already caught this ball!", ephemeral=True)
                return

            self.parent_view.is_caught = True
            catch_time = time.time()
            elapsed = round(catch_time - self.spawn_time, 1) + self.parent_view.penalty_time

            is_new, instance_id = add_catch(interaction.user.id, self.ball_name)
            new_str = " (New!)" if is_new else ""

            await interaction.response.send_message(
                f"{interaction.user.mention} catched **{self.ball_name}**{new_str} in {elapsed}s! (`#{instance_id}`)"
            )

            # Check achievements after catching
            from database import check_and_award_achievements
            newly = check_and_award_achievements(interaction.user.id)
            for name, reward in newly:
                await interaction.channel.send(
                    f"🏆 {interaction.user.mention} earned achievement **{name}** (+{reward} 🌻 Sunflowers)!"
                )

            await self.parent_view.disable_all()
        else:
            if self.parent_view.penalty_time == 0:
                self.parent_view.penalty_time = 10
            await interaction.response.send_message("Wrong name! Try again. (10s penalty added)", ephemeral=True)

class CatchView(discord.ui.View):
    def __init__(self, ball_name, needs_art, catch_chance=1.0):
        super().__init__(timeout=90)
        self.ball_name = ball_name
        self.spawn_time = time.time()
        self.is_caught = False
        self.penalty_time = 0
        self.message = None
        
        if needs_art:
            submit_button = discord.ui.Button(label="Submit Art", style=discord.ButtonStyle.secondary)
            submit_button.callback = self.submit_art_callback
            self.add_item(submit_button)

    async def disable_all(self):
        for item in self.children:
            item.disabled = True
        if self.message:
            await self.message.edit(view=self)
        self.stop()

    @discord.ui.button(label="Catch!", style=discord.ButtonStyle.primary)
    async def catch_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.is_caught:
            await interaction.response.send_message("This ball has already been caught!", ephemeral=True)
            return
            
        await interaction.response.send_modal(CatchModal(self.ball_name, self.spawn_time, self))

    async def submit_art_callback(self, interaction: discord.Interaction):
        GUILD_ID = 1432777444489953385
        SUBMIT_CHANNEL_ID = 1504947861203320862
        INVITE_LINK = "https://discord.gg/Z68qdCbrxM"

        if interaction.guild_id == GUILD_ID:
            await interaction.response.send_message(
                f"🎨 You can submit art for **{self.ball_name}** in <#{SUBMIT_CHANNEL_ID}>!",
                ephemeral=True
            )
        else:
            try:
                await interaction.user.send(
                    f"🎨 To submit art for **{self.ball_name}**, join our official server: {INVITE_LINK}"
                )
                await interaction.response.send_message("Sent you a DM with the submission link!", ephemeral=True)
            except discord.Forbidden:
                await interaction.response.send_message(
                    f"❌ I couldn't DM you! Join here to submit art: {INVITE_LINK}", 
                    ephemeral=True
                )

    async def on_timeout(self):
        if not self.is_caught:
            await self.disable_all()

class PaginationView(discord.ui.View):
    def __init__(self, pages, user, user_name, caught, total, percentage=0):
        super().__init__(timeout=60)
        self.pages = pages
        self.user = user
        self.user_name = user_name
        self.caught = caught
        self.total = total
        self.percentage = percentage
        self.current_page = 0

    async def send(self, ctx):
        self.message = await ctx.send(embed=self.create_embed(), view=self)

    def create_embed(self):
        embed = discord.Embed(
            title=f"🇺🇦 {self.user_name}'s Completion",
            description="\n".join(self.pages[self.current_page]),
            color=discord.Color.blue()
        )
        embed.add_field(name="Progress", value=f"{self.caught}/{self.total} ({self.percentage:.1f}%)")
        embed.set_footer(text=f"Page {self.current_page + 1}/{len(self.pages)}")
        return embed

    @discord.ui.button(label="Previous", style=discord.ButtonStyle.secondary, disabled=True)
    async def previous_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page -= 1
        self.update_buttons()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    @discord.ui.button(label="Next", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page += 1
        self.update_buttons()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    def update_buttons(self):
        self.previous_button.disabled = (self.current_page == 0)
        self.next_button.disabled = (self.current_page == len(self.pages) - 1)
        if len(self.pages) <= 1:
            self.next_button.disabled = True

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("❌ This menu is not for you!", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message:
            await self.message.edit(view=self)

class ServerListView(discord.ui.View):
    def __init__(self, bot, admin_id):
        super().__init__(timeout=300)
        self.bot = bot
        self.admin_id = admin_id
        self.guilds = list(bot.guilds)
        self.guilds.sort(key=lambda g: g.member_count, reverse=True)
        self.pages = [self.guilds[i:i + 25] for i in range(0, len(self.guilds), 25)]
        if not self.pages:
            self.pages = [[]]
        self.current_page = 0
        self.selected_guild_id = None
        self.message = None
        self.update_components()

    def update_components(self):
        self.clear_items()
        
        # Add Select Menu
        current_guilds = self.pages[self.current_page]
        options = []
        for g in current_guilds:
            options.append(discord.SelectOption(label=g.name[:100], description=f"Members: {g.member_count}", value=str(g.id)))
            
        if not options:
            options.append(discord.SelectOption(label="No servers found", value="0"))

        select = discord.ui.Select(placeholder="Select a server...", options=options, disabled=(len(options) == 0 or options[0].value == "0"))
        
        async def select_callback(interaction: discord.Interaction):
            self.selected_guild_id = int(select.values[0])
            await interaction.response.defer()
            
        select.callback = select_callback
        self.add_item(select)
        
        # Add Invite Button
        btn_invite = discord.ui.Button(label="Create Invite", style=discord.ButtonStyle.success)
        btn_invite.callback = self.invite_callback
        self.add_item(btn_invite)
        
        # Pagination Buttons
        if len(self.pages) > 1:
            btn_prev = discord.ui.Button(label="Previous", style=discord.ButtonStyle.secondary, disabled=(self.current_page == 0))
            btn_prev.callback = self.prev_page
            
            btn_next = discord.ui.Button(label="Next", style=discord.ButtonStyle.secondary, disabled=(self.current_page == len(self.pages) - 1))
            btn_next.callback = self.next_page
            
            self.add_item(btn_prev)
            self.add_item(btn_next)

    def create_embed(self):
        embed = discord.Embed(
            title="🌐 Bot Servers",
            description=f"Total Servers: {len(self.guilds)}",
            color=discord.Color.blurple()
        )
        embed.set_footer(text=f"Page {self.current_page + 1}/{len(self.pages)}")
        return embed

    async def send(self, ctx):
        self.message = await ctx.send(embed=self.create_embed(), view=self)

    async def prev_page(self, interaction: discord.Interaction):
        self.current_page -= 1
        self.selected_guild_id = None
        self.update_components()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    async def next_page(self, interaction: discord.Interaction):
        self.current_page += 1
        self.selected_guild_id = None
        self.update_components()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    async def invite_callback(self, interaction: discord.Interaction):
        if not self.selected_guild_id:
            await interaction.response.send_message("❌ Please select a server from the dropdown first.", ephemeral=True)
            return
            
        guild = self.bot.get_guild(self.selected_guild_id)
        if not guild:
            await interaction.response.send_message("❌ Cannot find that server.", ephemeral=True)
            return
            
        # Try to find a channel to create invite
        invite = None
        for channel in guild.text_channels:
            if channel.permissions_for(guild.me).create_instant_invite:
                try:
                    invite = await channel.create_invite(max_age=3600, max_uses=1, reason="Admin requested invite.")
                    break
                except Exception:
                    continue
                    
        if invite:
            try:
                await interaction.user.send(f"Here is your invite for **{guild.name}**: {invite.url}")
                await interaction.response.send_message(f"✅ Invite for **{guild.name}** sent to your DMs!", ephemeral=True)
            except discord.Forbidden:
                await interaction.response.send_message(f"✅ I couldn't DM you, so here is the invite for **{guild.name}**: {invite.url}", ephemeral=True)
        else:
            await interaction.response.send_message(f"❌ I do not have permission to create invites in **{guild.name}**.", ephemeral=True)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.admin_id:
            await interaction.response.send_message("❌ This menu is not for you!", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except:
                pass
