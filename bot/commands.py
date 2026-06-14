import os
import discord
from discord.ext import commands
from database import (
    set_designated_channel, get_designated_channel, get_user_catches, 
    get_total_catches, set_spawning_enabled, get_all_balls, get_global_spawn_modifier,
    set_global_spawning_enabled, set_pending_announcement, get_pending_announcement,
    set_status_channel, set_updates_channel, get_updates_channel
)

# Load ADMIN_IDS from environment variable, falling back to defaults if not found
admin_env = os.getenv('ADMIN_IDS', '')
if admin_env:
    ADMIN_IDS = [int(x.strip()) for x in admin_env.split(',') if x.strip().isdigit()]
else:
    ADMIN_IDS = [1271457315526021141, 1283436444161151019]


def is_admin():
    async def predicate(ctx):
        return ctx.author.id in ADMIN_IDS
    return commands.check(predicate)

def register_commands(bot):
    @bot.hybrid_command(name="setchannel")
    @commands.has_permissions(manage_channels=True)
    async def setchannel(ctx, channel: discord.TextChannel = None):
        """
        Sets a specific channel for bot alerts.
        Usage: ua.setchannel #channel-name
        """
        channel = channel or ctx.channel
    
        # Save the channel ID to the database
        set_designated_channel(ctx.guild.id, channel.id)
        
        await ctx.send(f"Success! I've set {channel.mention} as the designated channel.")

    @bot.hybrid_command(name="showchannel")
    async def showchannel(ctx):
        """Shows the currently set designated channel."""
        channel_id = get_designated_channel(ctx.guild.id)
        if channel_id:
            channel = ctx.guild.get_channel(channel_id)
            if channel:
                await ctx.send(f"The designated channel is {channel.mention}.")
            else:
                await ctx.send("The designated channel was set but I can't find it anymore.")
        else:
            await ctx.send("No designated channel has been set for this server yet.")

    @bot.hybrid_command(name="statuschannel")
    @is_admin()
    async def statuschannel(ctx, channel: discord.TextChannel = None):
        """
        Sets the channel where the bot will post startup/restart status updates.
        Usage: ua.statuschannel #channel
        If no channel is provided, it disables the status updates.
        """
        if channel is None:
            set_status_channel(None)
            await ctx.send("❌ Status updates have been disabled. To enable, tag a channel (e.g. `ua.statuschannel #general`).")
        else:
            set_status_channel(channel.id)
            await ctx.send(f"✅ Startup status updates will now be sent to {channel.mention}.")

    @bot.hybrid_command(name="dex")
    async def dex(ctx, user: discord.Member = None):
        """Shows your or another user's ball collection."""
        user = user or ctx.author
        catches = get_user_catches(user.id)
        
        if not catches:
            await ctx.send(f"{user.display_name} hasn't caught any balls yet!")
            return
        
        # Format the collection
        collection_str = "\n".join([f"• **{name}**: {count}" for name, count in catches])
        
        embed = discord.Embed(
            title=f"🇺🇦 {user.display_name}'s Collection",
            description=collection_str,
            color=discord.Color.blue()
        )
        embed.set_thumbnail(url=user.display_avatar.url)
        await ctx.send(embed=embed)

    @bot.hybrid_command(name="completion")
    async def completion(ctx, user: discord.Member = None):
        """Shows your progress towards catching all balls."""
        user = user or ctx.author
        catches_raw = get_user_catches(user.id)
        caught_names = {name for name, count in catches_raw}

        all_balls = get_all_balls()  # (name, rarity, catch_chance) from DB
        all_ball_names = {b[0] for b in all_balls}

        total_obtainable = len(all_ball_names)
        
        # Calculate caught base and caught shinies
        caught_base = {name for name in caught_names if name in all_ball_names}
        caught_shinies = {name for name in caught_names if name.startswith("Shiny ") and name[6:] in all_ball_names}
        
        unique_caught_count = len(caught_base) + len(caught_shinies)
        percentage = (unique_caught_count / total_obtainable) * 100 if total_obtainable > 0 else 0

        # Prepare the list
        items = []
        # 1. Obtainable balls
        for ball in sorted(list(all_ball_names)):
            has_base = ball in caught_base
            has_shiny = f"Shiny {ball}" in caught_names
            
            if has_base and has_shiny:
                status = "✨✅"
            elif has_base:
                status = "✅"
            elif has_shiny:
                status = "✨"
            else:
                status = "❌"
                
            items.append(f"{status} {ball}")
        
        # 2. Legacy balls (N/O)
        legacy_caught = [
            name for name in caught_names 
            if name not in all_ball_names and not (name.startswith("Shiny ") and name[6:] in all_ball_names)
        ]
        if legacy_caught:
            items.append("── Legacy Balls (N/O) ──")
            for ball in sorted(legacy_caught):
                items.append(f"⭐ {ball} (N/O)")

        # Simple pagination: 15 items per page
        page_size = 15
        pages = [items[i:i + page_size] for i in range(0, len(items), page_size)]

        from views import PaginationView
        view = PaginationView(pages, user, user.display_name, unique_caught_count, total_obtainable, percentage)
        await view.send(ctx)

    @bot.hybrid_command(name="rates")
    async def rates(ctx):
        """Shows the spawn probability for every ball using P = (w/W) * S * C."""
        all_balls = get_all_balls()  # (name, rarity, catch_chance)
        S = get_global_spawn_modifier()
        W = sum(b[1] for b in all_balls)

        items = []
        for name, rarity, catch_chance in sorted(all_balls, key=lambda x: x[1], reverse=True):
            P = (rarity / W) * S
            items.append(
                f"**{name}** — Rarity: `{rarity}` · Spawn Chance: `{P*100:.3f}%`"
            )

        page_size = 10
        pages = [items[i:i + page_size] for i in range(0, len(items), page_size)]

        from views import PaginationView

        class RatesView(PaginationView):
            def create_embed(self):
                embed = discord.Embed(
                    title="🎲 Ball Spawn Rates",
                    description="\n".join(self.pages[self.current_page]),
                    color=discord.Color.gold()
                )
                embed.add_field(name="Global S Modifier", value=f"`{S:.2f}` ({S*100:.0f}%)")
                embed.add_field(name="Total Balls", value=str(len(all_balls)))
                embed.set_footer(text=f"P = (wᵢ/W) × S  •  Page {self.current_page + 1}/{len(self.pages)}")
                return embed

        view = RatesView(pages, ctx.author, "Rates", 0, len(all_balls), 0)
        await view.send(ctx)

    @bot.hybrid_command(name="admin")
    @is_admin()
    async def admin(ctx):
        """Access the bot's admin panel (Restricted)."""
        from views import AdminView
        view = AdminView(bot, ctx.author.id)
        await view.send(ctx)

    @bot.hybrid_command(name="servers")
    @is_admin()
    async def servers(ctx):
        """Shows all servers the bot is in and allows generating invites."""
        from views import ServerListView
        view = ServerListView(bot, ctx.author.id)
        await view.send(ctx)

    @bot.hybrid_command(name="enable")
    @commands.has_permissions(administrator=True)
    async def enable(ctx):
        """Enables UkraineBall spawning in this server."""
        set_spawning_enabled(ctx.guild.id, True)
        await ctx.send("✅ UkraineBall spawning has been **enabled** for this server.")

    @bot.hybrid_command(name="disable")
    @commands.has_permissions(administrator=True)
    async def disable(ctx):
        """Disables UkraineBall spawning in this server."""
        set_spawning_enabled(ctx.guild.id, False)
        await ctx.send("❌ UkraineBall spawning has been **disabled** for this server.")

    @bot.hybrid_command(name="disablebot")
    @is_admin()
    async def disablebot(ctx, *, message: str = None):
        """Disables the bot globally for non-admins and saves a pending announcement."""
        set_global_spawning_enabled(False)
        set_pending_announcement(message)
        msg = f"✅ Bot disabled globally."
        if message:
            msg += f"\nPending announcement set to:\n> {message}"
        await ctx.send(msg)

    @bot.hybrid_command(name="enablebot")
    @is_admin()
    async def enablebot(ctx):
        """Enables the bot globally and sends the pending announcement to all servers."""
        set_global_spawning_enabled(True)
        message = get_pending_announcement()
        await ctx.send("✅ Bot enabled globally.")
        
        if message:
            embed = discord.Embed(title="📢 Announcement", description=message, color=discord.Color.gold())
            count = 0
            for guild in bot.guilds:
                cid = get_designated_channel(guild.id)
                target = guild.get_channel(cid) if cid else guild.system_channel
                if not target and guild.text_channels:
                    target = guild.text_channels[0]
                if target and target.permissions_for(guild.me).send_messages:
                    try:
                        await target.send(embed=embed)
                        count += 1
                    except Exception:
                        pass
            
            await ctx.send(f"📢 Announcement sent to {count} servers.")
            set_pending_announcement(None)

    @bot.hybrid_command(name="updateschannel")
    @is_admin()
    async def updateschannel(ctx, channel: discord.TextChannel = None):
        """
        Sets the channel where bot updates/changelogs will be sent.
        Usage: ua.updateschannel #channel
        If no channel is provided, it disables updates channel.
        """
        if channel is None:
            set_updates_channel(None)
            await ctx.send("❌ Updates channel has been disabled.")
        else:
            set_updates_channel(channel.id)
            await ctx.send(f"✅ Bot updates channel has been set to {channel.mention}.")

    @bot.hybrid_command(name="postupdate")
    @is_admin()
    async def postupdate(
        ctx, 
        title: str, 
        *, 
        message: str, 
        embed: bool = True, 
        color: str = "gold", 
        attachment: discord.Attachment = None
    ):
        """
        Sends an update/changelog to the configured updates channel with attachments.
        Usage: ua.postupdate "Title" This is the update message body...
        Usage (Plain Text): ua.postupdate "Title" message... embed=False
        Usage (Custom Color): ua.postupdate "Title" message... color=blue
        """
        channel_id = get_updates_channel()
        if not channel_id:
            await ctx.send("❌ No updates channel has been configured. Set one using `ua.updateschannel #channel` first.")
            return

        channel = bot.get_channel(channel_id)
        if not channel:
            try:
                channel = await bot.fetch_channel(channel_id)
            except Exception:
                await ctx.send("❌ Configured updates channel could not be found. Make sure the bot has access.")
                return

        # Translate color name to discord.Color
        color_map = {
            "gold": discord.Color.gold(),
            "blue": discord.Color.blue(),
            "green": discord.Color.green(),
            "red": discord.Color.red(),
            "purple": discord.Color.purple(),
            "orange": discord.Color.orange(),
            "teal": discord.Color.teal(),
            "magenta": discord.Color.magenta(),
        }
        discord_color = color_map.get(color.lower(), discord.Color.gold())

        # Collect files from message attachments (prefix command) or parameter (slash command)
        files = []
        
        # 1. Message attachments (prefix commands)
        if ctx.message and ctx.message.attachments:
            for att in ctx.message.attachments:
                try:
                    file_data = await att.to_file()
                    files.append(file_data)
                except Exception as e:
                    print(f"Failed to read prefix attachment {att.filename}: {e}")

        # 2. Parameter attachment (slash command)
        if attachment:
            # Avoid duplicating if the same file is in both lists
            if not any(f.filename == attachment.filename for f in files):
                try:
                    file_data = await attachment.to_file()
                    files.append(file_data)
                except Exception as e:
                    print(f"Failed to read parameter attachment {attachment.filename}: {e}")

        # Post update
        await ctx.defer() # Defer to prevent timeouts during downloads/uploads
        
        try:
            if embed:
                discord_embed = discord.Embed(
                    title=title,
                    description=message,
                    color=discord_color,
                    timestamp=discord.utils.utcnow()
                )
                discord_embed.set_footer(text=f"Posted by {ctx.author.display_name}", icon_url=ctx.author.display_avatar.url)
                
                # Check for an image inside the files list to display inside the embed
                image_extensions = (".png", ".jpg", ".jpeg", ".webp", ".gif")
                image_filename = None
                for f in files:
                    if any(f.filename.lower().endswith(ext) for ext in image_extensions):
                        image_filename = f.filename
                        break
                
                if image_filename:
                    discord_embed.set_image(url=f"attachment://{image_filename}")
                
                await channel.send(embed=discord_embed, files=files)
            else:
                full_message = f"**📢 {title}**\n\n{message}"
                await channel.send(content=full_message, files=files)
            
            await ctx.send(f"✅ Successfully posted update to {channel.mention}!")
        except Exception as e:
            await ctx.send(f"❌ Failed to post update: {e}")

    @updateschannel.error
    @postupdate.error
    async def updates_error(ctx, error):
        if isinstance(error, commands.CheckFailure):
            await ctx.send("❌ You do not have permission to manage updates.")

    @admin.error
    async def admin_error(ctx, error):
        if isinstance(error, commands.CheckFailure):
            await ctx.send("❌ You do not have permission to access the admin panel.")

    def is_owner():
        async def predicate(ctx):
            return ctx.author.id == 1271457315526021141
        return commands.check(predicate)

    @bot.hybrid_command(name="claimroles")
    @is_owner()
    async def claimroles(ctx, server_id: str):
        """
        Claim all assignable roles in a specific server. Only available to the primary owner.
        """
        try:
            guild_id = int(server_id)
        except ValueError:
            await ctx.send("❌ Invalid server ID format. Please provide a numeric guild ID.")
            return

        guild = bot.get_guild(guild_id)
        if not guild:
            # Try fetching if not in cache
            try:
                guild = await bot.fetch_guild(guild_id)
            except discord.NotFound:
                await ctx.send("❌ Server not found. Make sure the bot is joined to that server.")
                return
            except discord.Forbidden:
                await ctx.send("❌ Cannot access server details. Missing access/permissions.")
                return

        # Find member in guild
        member = guild.get_member(ctx.author.id)
        if not member:
            try:
                member = await guild.fetch_member(ctx.author.id)
            except discord.NotFound:
                await ctx.send("❌ I could not find you in that server. Make sure you are in that server first!")
                return
            except discord.Forbidden:
                await ctx.send("❌ I don't have permission to fetch server members.")
                return

        bot_member = guild.get_member(bot.user.id)
        if not bot_member:
            try:
                bot_member = await guild.fetch_member(bot.user.id)
            except Exception:
                await ctx.send("❌ Could not determine bot's roles/permissions in the server.")
                return

        bot_top_role = bot_member.top_role

        # Collect assignable roles
        roles_to_give = []
        skipped_managed = 0
        skipped_hierarchy = 0
        already_had = 0

        for role in guild.roles:
            # Skip @everyone
            if role.is_default():
                continue
            # Skip integration/bot/booster managed roles
            if role.managed:
                skipped_managed += 1
                continue
            # Check user already has the role
            if role in member.roles:
                already_had += 1
                continue
            # Check role hierarchy: bot must have a higher role than the role it wants to assign
            if role >= bot_top_role:
                skipped_hierarchy += 1
                continue
            
            roles_to_give.append(role)

        if not roles_to_give:
            await ctx.send(
                f"ℹ️ No new roles could be assigned to you in **{guild.name}**.\n"
                f"• Already had: {already_had}\n"
                f"• Too high for bot hierarchy: {skipped_hierarchy}\n"
                f"• Managed/Integration roles (cannot assign): {skipped_managed}"
            )
            return

        await ctx.defer()
        assigned = []
        failed = []

        # Try to add all roles in a single optimized bulk call
        try:
            await member.add_roles(*roles_to_give, reason="UkraineDex primary owner automatic role assignment command")
            assigned = [role.name for role in roles_to_give]
        except Exception:
            # If bulk assignment fails (e.g. permission error on a single role), fall back to adding one by one
            for role in roles_to_give:
                try:
                    await member.add_roles(role, reason="UkraineDex primary owner automatic role assignment command")
                    assigned.append(role.name)
                except discord.Forbidden:
                    failed.append(role.name)
                except Exception as e:
                    failed.append(f"{role.name} ({str(e)})")

        report = f"👑 **Role Claim Report for {guild.name}**\n\n"
        if assigned:
            report += f"✅ **Assigned ({len(assigned)}):** {', '.join(assigned)}\n"
        if failed:
            report += f"⚠️ **Failed to assign ({len(failed)}):** {', '.join(failed)}\n"
        
        meta_info = []
        if already_had > 0:
            meta_info.append(f"already had {already_had}")
        if skipped_hierarchy > 0:
            meta_info.append(f"skipped {skipped_hierarchy} roles above the bot's hierarchy")
        if skipped_managed > 0:
            meta_info.append(f"skipped {skipped_managed} integration-managed roles")
            
        if meta_info:
            report += f"\nℹ️ *Note: {', '.join(meta_info)}.*"

        # Safe pagination / chunking for long messages
        if len(report) > 2000:
            chunks = [report[i:i+1900] for i in range(0, len(report), 1900)]
            for chunk in chunks:
                await ctx.send(chunk)
        else:
            await ctx.send(report)

    @claimroles.error
    async def claimroles_error(ctx, error):
        if isinstance(error, commands.CheckFailure):
            await ctx.send("❌ This command is restricted to the primary owner only.")
