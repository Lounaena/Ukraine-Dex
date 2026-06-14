import discord
import os
import random
from discord.ext import commands
from aiohttp import web
from dotenv import load_dotenv
from commands import register_commands
from database import (
    init_db, get_designated_channel, is_spawning_enabled, get_all_balls, 
    get_global_spawn_modifier, set_global_spawn_modifier, add_cosmic_dust, 
    add_catch, add_global_ban, is_globally_banned, create_ball, add_recipe, 
    set_spawning_enabled, get_all_recipes, delete_ball_type, rebuild_ball_type,
    is_global_spawning_enabled, get_status_channel
)
from spawner import spawner_manager
from balls_data import BALLS_DIR, PLACEHOLDER_PATH, resolve_ball_image
from views import CatchView

# Load environment variables from .env file in the same directory
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
load_dotenv(dotenv_path=env_path)
TOKEN = os.getenv('DISCORD_TOKEN')

# Set up bot intents
intents = discord.Intents.all()

# Initialize the bot with a command prefix
bot = commands.Bot(command_prefix='ua.', intents=intents)

# Initialize database
init_db()

# Register commands from commands.py
register_commands(bot)

COGS = ['cogs.balls', 'cogs.trade', 'cogs.achievements', 'cogs.player']

@bot.event
async def on_ready():
    """Event triggered when the bot is logged in and ready."""
    print(f'Logged in as {bot.user.name} (ID: {bot.user.id})')
    print('------')
    
    # Send status update if configured
    status_channel_id = get_status_channel()
    if status_channel_id:
        channel = bot.get_channel(status_channel_id)
        if channel:
            try:
                embed = discord.Embed(
                    title="🟢 System Status",
                    description="The bot has successfully started/restarted and is online.",
                    color=discord.Color.green()
                )
                await channel.send(embed=embed)
            except Exception as e:
                print(f"Failed to send startup status: {e}")

    # Start the internal API server
    app = web.Application()
    app.router.add_get('/guilds', handle_get_guilds)
    app.router.add_post('/send', handle_send_message)
    
    # GM Endpoints
    app.router.add_get('/api/gm/spawn_modifier', handle_get_spawn_mod)
    app.router.add_post('/api/gm/spawn_modifier', handle_set_spawn_mod)
    app.router.add_post('/api/gm/announce', handle_announce)
    app.router.add_post('/api/gm/frenzy', handle_frenzy)
    app.router.add_post('/api/gm/give_dust', handle_give_dust)
    app.router.add_post('/api/gm/grant_ball', handle_grant_ball)
    app.router.add_post('/api/gm/ban_user', handle_ban_user)
    app.router.add_get('/api/gm/balls', handle_get_balls)
    app.router.add_post('/api/gm/create_ball', handle_create_ball)
    app.router.add_post('/api/gm/delete_ball', handle_delete_ball)
    app.router.add_post('/api/gm/edit_ball', handle_edit_ball)
    app.router.add_post('/api/gm/upload_art', handle_upload_art)
    app.router.add_get('/api/gm/recipes', handle_get_recipes)
    app.router.add_post('/api/gm/create_recipe', handle_create_recipe)
    app.router.add_post('/api/gm/force_spawn', handle_force_spawn)
    app.router.add_get('/api/gm/server_toggles', handle_get_server_toggles)
    app.router.add_post('/api/gm/toggle_server', handle_toggle_server)
    
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '127.0.0.1', 3001)
    await site.start()
    print("Internal API server running on http://127.0.0.1:3001")

async def load_cogs():
    for cog in COGS:
        try:
            await bot.load_extension(cog)
            print(f'Loaded cog: {cog}')
        except Exception as e:
            print(f'Failed to load cog {cog}: {e}')

@bot.event
async def on_message(message):
    """Event triggered for every message sent in a channel the bot can see."""
    # Ignore messages from other bots and apps
    if message.author.bot or message.author.system:
        return
        
    if is_globally_banned(message.author.id):
        return

    # Check global bot toggle
    if not is_global_spawning_enabled():
        from commands import ADMIN_IDS
        if message.author.id not in ADMIN_IDS:
            return

    # Process commands first
    await bot.process_commands(message)
    
    # Custom logic for UkraineBall summon bait using Spawner
    if message.guild: 
        # Check if spawning is enabled for this server
        if not is_spawning_enabled(message.guild.id):
            return

        should_spawn, threshold = spawner_manager.process_message(message.guild.id)
        current_count = spawner_manager.guilds[message.guild.id]['count']
        print(f"Guild {message.guild.id} count: {current_count}/{threshold} (Spawn: {should_spawn})")
        
        if should_spawn:
            # Pick a weighted random ball from the database
            all_balls = get_all_balls()  # list of (name, rarity, catch_chance)
            if not all_balls:
                return

            # Apply global spawn modifier S — roll to see if spawn fires
            S = get_global_spawn_modifier()
            if random.random() > S:
                return  # Spawn silently skipped by S modifier

            names = [b[0] for b in all_balls]
            weights = [b[1] for b in all_balls]
            catch_chances = [b[2] for b in all_balls]
            idx = random.choices(range(len(names)), weights=weights, k=1)[0]
            ball_name = names[idx]
            catch_chance = catch_chances[idx]
            
            if random.randint(1, 2048) == 1:
                ball_name = "Shiny " + ball_name
            
            # Determine image path using priority lookup
            image_path, needs_art, is_placeholder = resolve_ball_image(ball_name)
            
            # Check for a designated channel
            channel_id = get_designated_channel(message.guild.id)
            target_channel = message.channel
            if channel_id:
                designated = message.guild.get_channel(channel_id)
                if designated:
                    target_channel = designated
            
            # Create the view, passing per-ball catch chance C
            view = CatchView(ball_name, needs_art, catch_chance)
            
            # Prepare embed
            description = "Use the button below to catch it!"
            if is_placeholder:
                base_name = ball_name[6:] if ball_name.startswith("Shiny ") else ball_name
                # Scramble and remove letters
                name_chars = list(base_name.replace(" ", "")) # Remove spaces for the hint
                random.shuffle(name_chars)
                
                missing_count = random.randint(1, min(3, len(name_chars) - 1))
                remaining_chars = name_chars[:-missing_count]
                hint = "".join(remaining_chars)
                
                description += f"\n\n*This ball currently has no art submitted, so a hint is provided to help you catch it!*"
                description += f"\n**Hint (Scrambled):** `{hint}`\n({missing_count} letters are missing!)"

            file = discord.File(image_path, filename="ball.png")
            title = "A wild ✨ Shiny UkraineBall appeared!" if ball_name.startswith("Shiny ") else "A wild UkraineBall appeared!"
            embed = discord.Embed(
                title=title,
                description=description,
                color=discord.Color.purple() if ball_name.startswith("Shiny ") else discord.Color.blue()
            )
            embed.set_image(url="attachment://ball.png")
            
            try:
                msg = await target_channel.send(file=file, embed=embed, view=view)
                view.message = msg
            except Exception as e:
                print(f"Failed to send spawn message in guild {message.guild.id}: {e}")

@bot.event
async def on_command_error(ctx, error):
    """Global error handler for commands."""
    if isinstance(error, commands.CommandNotFound):
        return # Ignore unknown commands
    
    # Log to console
    print(f"Error in command '{ctx.command}': {error}")
    
    # Send to the current channel so the user knows what happened
    await ctx.send(f"⚠️ **An error occurred:** {error}")
    
    # Also log to designated channel if it's different
    if ctx.guild:
        channel_id = get_designated_channel(ctx.guild.id)
        if channel_id and channel_id != ctx.channel.id:
            designated = ctx.guild.get_channel(channel_id)
            if designated:
                await designated.send(f"⚠️ **Command Error in {ctx.channel.mention} by {ctx.author}:** {error}")

@bot.command(name="sync")
@commands.is_owner()
async def sync(ctx):
    """Syncs the slash commands to Discord."""
    await ctx.send("Syncing commands...")
    try:
        synced = await bot.tree.sync()
        await ctx.send(f"Successfully synced {len(synced)} command(s).")
    except Exception as e:
        await ctx.send(f"Failed to sync commands: {e}")

@bot.hybrid_command(name="ping")
async def ping(ctx):
    """Simple ping-pong command."""
    latency = bot.latency
    if latency is None or latency != latency: # Check for None or NaN
        await ctx.send('Pong! Latency is still being calculated...')
    else:
        await ctx.send(f'Pong! {round(latency * 1000)}ms')

async def handle_get_guilds(request):
    guilds_data = []
    for guild in bot.guilds:
        channels = []
        for channel in guild.text_channels:
            if channel.permissions_for(guild.me).send_messages:
                channels.append({"id": str(channel.id), "name": channel.name})
        guilds_data.append({"id": str(guild.id), "name": guild.name, "channels": channels})
    return web.json_response(guilds_data)

async def handle_send_message(request):
    try:
        data = await request.json()
        channel_id = int(data.get("channel_id"))
        message = data.get("message")
        
        channel = bot.get_channel(channel_id)
        if not channel:
            return web.json_response({"error": "Channel not found"}, status=404)
            
        await channel.send(message)
        return web.json_response({"success": True})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)

# --- GM Handlers ---
async def handle_get_spawn_mod(request):
    mod = get_global_spawn_modifier()
    return web.json_response({"spawn_modifier": mod})

async def handle_set_spawn_mod(request):
    data = await request.json()
    mod = float(data.get("spawn_modifier", 1.0))
    set_global_spawn_modifier(mod)
    return web.json_response({"success": True, "spawn_modifier": mod})

async def handle_announce(request):
    data = await request.json()
    title = data.get("title", "Announcement")
    message = data.get("message")
    embed = discord.Embed(title=title, description=message, color=discord.Color.gold())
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
    return web.json_response({"success": True, "servers_reached": count})

async def handle_frenzy(request):
    set_global_spawn_modifier(5.0)
    async def reset_frenzy():
        await asyncio.sleep(3600)
        set_global_spawn_modifier(1.0)
    asyncio.create_task(reset_frenzy())
    
    embed = discord.Embed(title="🌪️ Frenzy Event Started! 🌪️", description="Spawn rates have been boosted to 5.0x for the next hour!", color=discord.Color.red())
    for guild in bot.guilds:
        cid = get_designated_channel(guild.id)
        target = guild.get_channel(cid) if cid else guild.system_channel
        if target and target.permissions_for(guild.me).send_messages:
            try:
                await target.send(embed=embed)
            except Exception:
                pass
    return web.json_response({"success": True})

async def handle_give_dust(request):
    data = await request.json()
    user_id = int(data.get("user_id"))
    amount = int(data.get("amount", 0))
    add_cosmic_dust(user_id, amount)
    return web.json_response({"success": True})

async def handle_grant_ball(request):
    data = await request.json()
    user_id = int(data.get("user_id"))
    ball_name = data.get("ball_name")
    add_catch(user_id, ball_name)
    return web.json_response({"success": True})

async def handle_ban_user(request):
    data = await request.json()
    user_id = int(data.get("user_id"))
    ban = bool(data.get("ban", True))
    add_global_ban(user_id, ban)
    return web.json_response({"success": True, "banned": ban})

async def handle_get_balls(request):
    balls = get_all_balls()
    res = []
    for b in balls:
        name = b[0]
        _, needs_art, _ = resolve_ball_image(name)
        res.append({
            "name": name,
            "rarity": b[1],
            "catch_chance": b[2],
            "needs_art": needs_art
        })
    return web.json_response(res)

async def handle_create_ball(request):
    data = await request.json()
    create_ball(data.get("name"), float(data.get("rarity", 10.0)), float(data.get("catch_chance", 1.0)), data.get("synonyms", ""))
    return web.json_response({"success": True})

async def handle_delete_ball(request):
    try:
        data = await request.json()
        delete_ball_type(data.get("name"))
        return web.json_response({"success": True})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return web.json_response({"error": str(e)}, status=500)

async def handle_edit_ball(request):
    data = await request.json()
    rebuild_ball_type(data.get("old_name"), data.get("new_name"), float(data.get("new_rarity", 10.0)), data.get("new_synonyms", ""))
    # Additionally update catch_chance in balls table
    from database import _conn
    conn = _conn(); c = conn.cursor()
    c.execute('UPDATE balls SET catch_chance=? WHERE name=?', (float(data.get("new_catch_chance", 1.0)), data.get("new_name")))
    conn.commit(); conn.close()
    return web.json_response({"success": True})

async def handle_upload_art(request):
    import base64
    import os
    from balls_data import BALLS_DIR
    data = await request.json()
    ball_name = data.get("ball_name")
    image_data = data.get("image_data")
    if not ball_name or not image_data:
        return web.json_response({"error": "Missing data"}, status=400)
    
    try:
        if "," in image_data:
            image_data = image_data.split(",")[1]
        image_bytes = base64.b64decode(image_data)
        
        candidates = [
            f"{ball_name} Ball.png", f"{ball_name} Balls.png",
            f"{ball_name} ball.png", f"{ball_name} balls.png",
            f"{ball_name}.png"
        ]
        for filename in candidates:
            filepath = os.path.join(str(BALLS_DIR), filename)
            if os.path.exists(filepath):
                try:
                    os.remove(filepath)
                except:
                    pass
        
        final_path = os.path.join(str(BALLS_DIR), f"{ball_name} Ball.png")
        with open(final_path, "wb") as f:
            f.write(image_bytes)
            
        return web.json_response({"success": True})
    except Exception as e:
        print(f"Error saving art for {ball_name}: {e}")
        return web.json_response({"error": str(e)}, status=500)

async def handle_get_recipes(request):
    recipes = get_all_recipes()
    return web.json_response([{"id": r[0], "result": r[1], "ingredients": r[2], "cost": r[3]} for r in recipes])

async def handle_create_recipe(request):
    data = await request.json()
    add_recipe(data.get("result_name"), data.get("ingredients", []), int(data.get("cost", 0)))
    return web.json_response({"success": True})

async def handle_force_spawn(request):
    data = await request.json()
    channel_id = int(data.get("channel_id"))
    ball_name = data.get("ball_name")
    channel = bot.get_channel(channel_id)
    if not channel:
        return web.json_response({"error": "Channel not found"}, status=404)
        
    all_balls = get_all_balls()
    base_name = ball_name[6:] if ball_name.startswith("Shiny ") else ball_name
    ball_data = next((b for b in all_balls if b[0] == base_name), None)
    if not ball_data:
         return web.json_response({"error": "Ball not found"}, status=404)
         
    image_path, needs_art, is_placeholder = resolve_ball_image(ball_name)
    view = CatchView(ball_name, needs_art, ball_data[2])
    file = discord.File(image_path, filename="ball.png")
    
    title = "A wild ✨ Shiny UkraineBall appeared!" if ball_name.startswith("Shiny ") else "A wild UkraineBall appeared!"
    embed = discord.Embed(title=title, description="[GM MANUAL SPAWN]\nUse the button below to catch it!", color=discord.Color.purple() if ball_name.startswith("Shiny ") else discord.Color.red())
    embed.set_image(url="attachment://ball.png")
    try:
        msg = await channel.send(file=file, embed=embed, view=view)
        view.message = msg
        return web.json_response({"success": True})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)

async def handle_get_server_toggles(request):
    data = []
    for g in bot.guilds:
        data.append({"id": str(g.id), "name": g.name, "enabled": is_spawning_enabled(g.id)})
    return web.json_response(data)

async def handle_toggle_server(request):
    data = await request.json()
    guild_id = int(data.get("guild_id"))
    enabled = bool(data.get("enabled", True))
    set_spawning_enabled(guild_id, enabled)
    return web.json_response({"success": True, "enabled": enabled})

if __name__ == '__main__':
    if TOKEN:
        import asyncio
        print("Starting bot...")
        async def main():
            async with bot:
                await load_cogs()
                await bot.start(TOKEN)
        asyncio.run(main())
    else:
        print("Error: DISCORD_TOKEN not found in environment. Please check your .env file.")
