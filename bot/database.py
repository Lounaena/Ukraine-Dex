import sqlite3
import os
from datetime import datetime
from config import DB_PATH

DEFAULT_BALLS = [
    ("Mala Tokmachka", 1.0), ("Kyiv", 3.0),
    ("Sevastopol", 5.0), ("Kharkiv", 6.0),
    ("Donetsk", 7.0), ("Dnipro", 8.0), ("Izmayil", 9.0),
    ("Myrhorod", 10.0), ("Svyatohirsk", 11.0),
    # Other oblasts set to common (11.0)
    ("Cherkasy", 11.0), ("Chernihiv", 11.0), ("Chernivtsi", 11.0),
    ("Ivano-Frankivsk", 11.0), ("Kherson", 11.0),
    ("Khmelnytskyi", 11.0), ("Kyiv Oblast", 11.0),
    ("Luhansk", 11.0), ("Lviv", 11.0), ("Mykolaiv", 11.0), ("Odesa", 11.0),
    ("Poltava", 11.0), ("Rivne", 11.0), ("Sumy", 11.0), ("Ternopil", 11.0),
    ("Vinnytsia", 11.0), ("Zhytomyr", 11.0),
]

DEFAULT_ACHIEVEMENTS = [
    ("First Steps",       "Catch your first ball.",                            10),
    ("Getting Started",   "Catch 10 balls total.",                             25),
    ("Collector",         "Catch 50 balls total.",                            100),
    ("Hoarder",           "Catch 100 balls total.",                           250),
    ("Ukraine Explorer",  "Catch at least one of each of the 33 base locations.", 500),
    ("Completionist",     "Catch every ball currently in the bot.",          1000),
    ("Generous",          "Give a ball to another user.",                      25),
    ("Trader",            "Complete your first trade.",                        50),
]

def _conn():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = _conn(); c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS guild_settings (
        guild_id INTEGER PRIMARY KEY, designated_channel_id INTEGER, spawning_enabled INTEGER DEFAULT 1)''')
    c.execute("PRAGMA table_info(guild_settings)")
    if 'spawning_enabled' not in [col[1] for col in c.fetchall()]:
        c.execute('ALTER TABLE guild_settings ADD COLUMN spawning_enabled INTEGER DEFAULT 1')

    c.execute('''CREATE TABLE IF NOT EXISTS balls (
        name TEXT PRIMARY KEY, rarity REAL NOT NULL DEFAULT 10.0,
        catch_chance REAL NOT NULL DEFAULT 1.0, has_custom_art INTEGER DEFAULT 0)''')
    c.execute("PRAGMA table_info(balls)")
    if 'catch_chance' not in [col[1] for col in c.fetchall()]:
        c.execute('ALTER TABLE balls ADD COLUMN catch_chance REAL NOT NULL DEFAULT 1.0')

    c.execute('''CREATE TABLE IF NOT EXISTS bot_settings (
        key TEXT PRIMARY KEY, value REAL NOT NULL)''')
    c.execute("INSERT OR IGNORE INTO bot_settings (key, value) VALUES ('spawn_modifier', 1.0)")

    try:
        c.execute('ALTER TABLE balls ADD COLUMN synonyms TEXT DEFAULT ""')
    except:
        pass

    c.execute('''CREATE TABLE IF NOT EXISTS bot_strings (
        key TEXT PRIMARY KEY, value TEXT NOT NULL)''')

    # Instance-based catch tracking
    c.execute('''CREATE TABLE IF NOT EXISTS caught_balls (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        ball_name TEXT NOT NULL,
        caught_at TEXT NOT NULL,
        is_favorite INTEGER DEFAULT 0,
        obtained_from INTEGER DEFAULT NULL)''')
    c.execute("PRAGMA table_info(caught_balls)")
    if 'obtained_from' not in [col[1] for col in c.fetchall()]:
        c.execute('ALTER TABLE caught_balls ADD COLUMN obtained_from INTEGER DEFAULT NULL')

    # Legacy count table kept for fast completion lookups
    c.execute('''CREATE TABLE IF NOT EXISTS user_catches (
        user_id INTEGER, ball_name TEXT, catch_count INTEGER DEFAULT 1,
        PRIMARY KEY (user_id, ball_name))''')

    c.execute('''CREATE TABLE IF NOT EXISTS player_profiles (
        user_id INTEGER PRIMARY KEY,
        description TEXT DEFAULT '',
        cosmic_dust INTEGER DEFAULT 0,
        privacy TEXT DEFAULT 'public',
        mention_policy TEXT DEFAULT 'always',
        donation_policy TEXT DEFAULT 'always')''')

    c.execute('''CREATE TABLE IF NOT EXISTS friends (
        user_id INTEGER, friend_id INTEGER, PRIMARY KEY(user_id, friend_id))''')

    c.execute('''CREATE TABLE IF NOT EXISTS blocks (
        user_id INTEGER, blocked_id INTEGER, PRIMARY KEY(user_id, blocked_id))''')

    c.execute('''CREATE TABLE IF NOT EXISTS achievements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        description TEXT NOT NULL,
        reward_dust INTEGER DEFAULT 0)''')

    c.execute('''CREATE TABLE IF NOT EXISTS user_achievements (
        user_id INTEGER, achievement_id INTEGER, earned_at TEXT,
        PRIMARY KEY(user_id, achievement_id))''')

    c.execute('''CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        initiator_id INTEGER NOT NULL, receiver_id INTEGER NOT NULL,
        status TEXT DEFAULT 'pending', created_at TEXT NOT NULL)''')

    c.execute('''CREATE TABLE IF NOT EXISTS trade_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        trade_id INTEGER NOT NULL, owner_id INTEGER NOT NULL,
        caught_ball_id INTEGER NOT NULL)''')

    c.execute('''CREATE TABLE IF NOT EXISTS crafting_recipes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        result_name TEXT NOT NULL,
        ingredients TEXT NOT NULL, -- Comma-separated sorted ball names
        sunflower_cost INTEGER DEFAULT 0)''')

    c.execute('''CREATE TABLE IF NOT EXISTS global_bans (
        user_id INTEGER PRIMARY KEY,
        banned_at TEXT NOT NULL)''')

    # Seed balls
    for name, rarity in DEFAULT_BALLS:
        c.execute('INSERT OR IGNORE INTO balls (name, rarity) VALUES (?, ?)', (name, rarity))

    # Seed achievements
    for name, desc, dust in DEFAULT_ACHIEVEMENTS:
        c.execute('INSERT OR IGNORE INTO achievements (name, description, reward_dust) VALUES (?, ?, ?)',
                  (name, desc, dust))

    # Migrate user_catches → caught_balls (one-time)
    c.execute("SELECT user_id, ball_name, catch_count FROM user_catches")
    rows = c.fetchall()
    for user_id, ball_name, count in rows:
        c.execute("SELECT COUNT(*) FROM caught_balls WHERE user_id=? AND ball_name=?", (user_id, ball_name))
        existing = c.fetchone()[0]
        needed = count - existing
        for _ in range(max(0, needed)):
            c.execute("INSERT INTO caught_balls (user_id, ball_name, caught_at) VALUES (?,?,?)",
                      (user_id, ball_name, datetime.utcnow().isoformat()))

    conn.commit()
    conn.close()

# ── Guild ─────────────────────────────────────────────────────────────────────

def set_designated_channel(guild_id, channel_id):
    conn = _conn(); c = conn.cursor()
    c.execute('''INSERT INTO guild_settings (guild_id, designated_channel_id) VALUES (?,?)
        ON CONFLICT(guild_id) DO UPDATE SET designated_channel_id=excluded.designated_channel_id''',
        (guild_id, channel_id))
    conn.commit(); conn.close()

def get_designated_channel(guild_id):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT designated_channel_id FROM guild_settings WHERE guild_id=?', (guild_id,))
    row = c.fetchone(); conn.close()
    return row[0] if row else None

def set_spawning_enabled(guild_id, enabled):
    conn = _conn(); c = conn.cursor()
    c.execute('''INSERT INTO guild_settings (guild_id, spawning_enabled) VALUES (?,?)
        ON CONFLICT(guild_id) DO UPDATE SET spawning_enabled=excluded.spawning_enabled''',
        (guild_id, 1 if enabled else 0))
    conn.commit(); conn.close()

def is_spawning_enabled(guild_id):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT spawning_enabled FROM guild_settings WHERE guild_id=?', (guild_id,))
    row = c.fetchone(); conn.close()
    return row[0] != 0 if row else True

# ── Bot settings ──────────────────────────────────────────────────────────────

def get_global_spawn_modifier():
    conn = _conn(); c = conn.cursor()
    c.execute("SELECT value FROM bot_settings WHERE key='spawn_modifier'")
    row = c.fetchone(); conn.close()
    return row[0] if row else 1.0

def set_global_spawn_modifier(value):
    conn = _conn(); c = conn.cursor()
    c.execute("INSERT INTO bot_settings(key,value) VALUES('spawn_modifier',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (value,))
    conn.commit(); conn.close()

def is_global_spawning_enabled():
    conn = _conn(); c = conn.cursor()
    c.execute("SELECT value FROM bot_settings WHERE key='global_spawning'")
    row = c.fetchone(); conn.close()
    return row[0] != 0.0 if row else True

def set_global_spawning_enabled(enabled):
    conn = _conn(); c = conn.cursor()
    c.execute("INSERT INTO bot_settings(key,value) VALUES('global_spawning',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (1.0 if enabled else 0.0,))
    conn.commit(); conn.close()

def set_pending_announcement(message):
    conn = _conn(); c = conn.cursor()
    if message is None:
        c.execute("DELETE FROM bot_strings WHERE key='pending_announcement'")
    else:
        c.execute("INSERT INTO bot_strings(key,value) VALUES('pending_announcement',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (message,))
    conn.commit(); conn.close()

def get_pending_announcement():
    conn = _conn(); c = conn.cursor()
    c.execute("SELECT value FROM bot_strings WHERE key='pending_announcement'")
    row = c.fetchone(); conn.close()
    return row[0] if row else None

def set_status_channel(channel_id):
    conn = _conn(); c = conn.cursor()
    c.execute("DELETE FROM bot_settings WHERE key='status_channel'")
    if channel_id is None:
        c.execute("DELETE FROM bot_strings WHERE key='status_channel'")
    else:
        c.execute("INSERT INTO bot_strings(key,value) VALUES('status_channel',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(channel_id),))
    conn.commit(); conn.close()

def get_status_channel():
    conn = _conn(); c = conn.cursor()
    c.execute("SELECT value FROM bot_strings WHERE key='status_channel'")
    row = c.fetchone()
    if row:
        conn.close()
        return int(row[0])
    c.execute("SELECT value FROM bot_settings WHERE key='status_channel'")
    row = c.fetchone(); conn.close()
    return int(row[0]) if row else None

def set_updates_channel(channel_id):
    conn = _conn(); c = conn.cursor()
    c.execute("DELETE FROM bot_settings WHERE key='updates_channel'")
    if channel_id is None:
        c.execute("DELETE FROM bot_strings WHERE key='updates_channel'")
    else:
        c.execute("INSERT INTO bot_strings(key,value) VALUES('updates_channel',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(channel_id),))
    conn.commit(); conn.close()

def get_updates_channel():
    conn = _conn(); c = conn.cursor()
    c.execute("SELECT value FROM bot_strings WHERE key='updates_channel'")
    row = c.fetchone()
    if row:
        conn.close()
        return int(row[0])
    c.execute("SELECT value FROM bot_settings WHERE key='updates_channel'")
    row = c.fetchone(); conn.close()
    return int(row[0]) if row else None

def add_global_ban(user_id, ban=True):
    conn = _conn(); c = conn.cursor()
    if ban:
        from datetime import datetime
        c.execute('INSERT OR IGNORE INTO global_bans (user_id, banned_at) VALUES (?, ?)', (user_id, datetime.utcnow().isoformat()))
    else:
        c.execute('DELETE FROM global_bans WHERE user_id=?', (user_id,))
    conn.commit(); conn.close()

def is_globally_banned(user_id):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT 1 FROM global_bans WHERE user_id=?', (user_id,))
    row = c.fetchone(); conn.close()
    return row is not None

# ── Ball catalogue ────────────────────────────────────────────────────────────

def create_ball(name, rarity, catch_chance=1.0, synonyms=""):
    conn = _conn(); c = conn.cursor()
    c.execute('INSERT OR REPLACE INTO balls (name, rarity, catch_chance, has_custom_art, synonyms) VALUES (?,?,?,0,?)',
              (name, rarity, catch_chance, synonyms))
    conn.commit(); conn.close()

def ball_exists(name):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT 1 FROM balls WHERE name=? COLLATE NOCASE', (name,))
    row = c.fetchone(); conn.close()
    return row is not None

def update_ball_rarity(name, new_rarity):
    conn = _conn(); c = conn.cursor()
    c.execute('UPDATE balls SET rarity=? WHERE name=? COLLATE NOCASE', (new_rarity, name))
    conn.commit(); conn.close()

def delete_ball_type(name):
    """Deletes a ball type and compensates owners with a ball of same rarity."""
    conn = _conn(); c = conn.cursor()
    
    # 1. Get rarity before deletion
    c.execute('SELECT rarity FROM balls WHERE name=? COLLATE NOCASE', (name,))
    row = c.fetchone()
    if not row:
        conn.close(); return
    rarity = row[0]
    
    # 2. Find all owners
    c.execute('SELECT DISTINCT user_id FROM caught_balls WHERE ball_name=? COLLATE NOCASE', (name,))
    owner_ids = [r[0] for r in c.fetchall()]
    
    # 3. Delete from balls table
    c.execute('DELETE FROM balls WHERE name=? COLLATE NOCASE', (name,))
    
    # 4. Compensate owners
    # Get all remaining balls of same rarity
    c.execute('SELECT name FROM balls WHERE rarity=?', (rarity,))
    same_rarity_balls = [r[0] for r in c.fetchall()]
    
    import random
    from datetime import datetime
    for uid in owner_ids:
        # Find which same-rarity balls they DON'T have
        c.execute('SELECT DISTINCT ball_name FROM caught_balls WHERE user_id=?', (uid,))
        owned = {r[0] for r in c.fetchall()}
        not_owned = [b for b in same_rarity_balls if b not in owned]
        
        if not_owned:
            reward = random.choice(not_owned)
            # Add reward instance
            c.execute('INSERT INTO caught_balls (user_id, ball_name, caught_at) VALUES (?,?,?)',
                      (uid, reward, datetime.now().isoformat()))
            # Update user_catches for count
            c.execute('INSERT INTO user_catches (user_id, ball_name, catch_count) VALUES (?,?,1) ON CONFLICT(user_id, ball_name) DO UPDATE SET catch_count=catch_count+1',
                      (uid, reward))
            
    # 5. Clean up pending trades involving this ball
    c.execute('''
        UPDATE trades SET status='cancelled'
        WHERE id IN (
            SELECT ti.trade_id FROM trade_items ti
            JOIN caught_balls cb ON ti.caught_ball_id = cb.id
            WHERE cb.ball_name=? COLLATE NOCASE
        )
    ''', (name,))

    # 6. Remove the original instances of the deleted ball from everyone
    c.execute('DELETE FROM caught_balls WHERE ball_name=? COLLATE NOCASE', (name,))
    c.execute('DELETE FROM user_catches WHERE ball_name=? COLLATE NOCASE', (name,))
    
    # 7. Clean up crafting recipes
    c.execute('SELECT id, ingredients, result_name FROM crafting_recipes')
    recipes = c.fetchall()
    for rid, ingredients, result_name in recipes:
        if result_name.lower() == name.lower():
            c.execute('DELETE FROM crafting_recipes WHERE id=?', (rid,))
        else:
            ing_list = [i.strip().lower() for i in ingredients.split(',')]
            if name.lower() in ing_list:
                c.execute('DELETE FROM crafting_recipes WHERE id=?', (rid,))

    # 8. Delete associated art files from disk
    try:
        from config import BALLS_DIR
        candidates = [
            f"{name} Ball.png", f"{name} Balls.png",
            f"{name} ball.png", f"{name} balls.png",
            f"{name}.png"
        ]
        for filename in candidates:
            filepath = os.path.join(str(BALLS_DIR), filename)
            if os.path.exists(filepath):
                try:
                    os.remove(filepath)
                except:
                    pass
    except Exception as e:
        print(f"Failed to delete art files for {name}: {e}")

    conn.commit(); conn.close()

def rebuild_ball_type(old_name, new_name, new_rarity, new_synonyms=""):
    """Replaces a ball type entirely, converting all existing user instances."""
    conn = _conn(); c = conn.cursor()
    
    # 1. Update the ball catalogue
    c.execute('UPDATE balls SET name=?, rarity=?, synonyms=? WHERE name=? COLLATE NOCASE',
              (new_name, new_rarity, new_synonyms, old_name))
    
    # 2. Update all user instances
    c.execute('UPDATE caught_balls SET ball_name=? WHERE ball_name=? COLLATE NOCASE',
              (new_name, old_name))
    
    # 3. Update legacy count table (Merge counts if new_name already exists for user)
    c.execute('''
        INSERT INTO user_catches (user_id, ball_name, catch_count)
        SELECT user_id, ?, catch_count FROM user_catches WHERE ball_name=? COLLATE NOCASE
        ON CONFLICT(user_id, ball_name) DO UPDATE SET catch_count = catch_count + excluded.catch_count
    ''', (new_name, old_name))
    
    # 4. Remove old stats entries
    c.execute('DELETE FROM user_catches WHERE ball_name=? COLLATE NOCASE', (old_name,))
    
    conn.commit(); conn.close()

def get_all_balls():
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT name, rarity, catch_chance FROM balls ORDER BY rarity DESC')
    rows = c.fetchall(); conn.close()
    return rows

def get_ball_data(name):
    """Returns (rarity, catch_chance, synonyms)"""
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT rarity, catch_chance, synonyms FROM balls WHERE name=? COLLATE NOCASE', (name,))
    row = c.fetchone(); conn.close()
    return row if row else (10.0, 1.0, "")

def get_ball_rarity(name):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT rarity FROM balls WHERE name=? COLLATE NOCASE', (name,))
    row = c.fetchone(); conn.close()
    return row[0] if row else 10.0

def mark_ball_art(name, has_art):
    conn = _conn(); c = conn.cursor()
    c.execute('UPDATE balls SET has_custom_art=? WHERE name=?', (1 if has_art else 0, name))
    conn.commit(); conn.close()

# ── Catches (instance model) ──────────────────────────────────────────────────

def add_catch(user_id, ball_name):
    """Returns (is_new_type, instance_id)."""
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT 1 FROM user_catches WHERE user_id=? AND ball_name=?', (user_id, ball_name))
    is_new = c.fetchone() is None
    if is_new:
        c.execute('INSERT INTO user_catches (user_id, ball_name, catch_count) VALUES (?,?,1)', (user_id, ball_name))
    else:
        c.execute('UPDATE user_catches SET catch_count=catch_count+1 WHERE user_id=? AND ball_name=?', (user_id, ball_name))
    c.execute('INSERT INTO caught_balls (user_id, ball_name, caught_at) VALUES (?,?,?)',
              (user_id, ball_name, datetime.utcnow().isoformat()))
    instance_id = c.lastrowid
    c.execute('INSERT OR IGNORE INTO player_profiles (user_id) VALUES (?)', (user_id,))
    conn.commit(); conn.close()
    return is_new, instance_id

def get_user_catches(user_id):
    """Returns (ball_name, catch_count) for completion/dex."""
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT ball_name, catch_count FROM user_catches WHERE user_id=?', (user_id,))
    rows = c.fetchall(); conn.close()
    return rows

def get_user_ball_instances(user_id, page=0, page_size=15):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT id, ball_name, caught_at, is_favorite FROM caught_balls WHERE user_id=? ORDER BY caught_at DESC LIMIT ? OFFSET ?',
              (user_id, page_size, page * page_size))
    rows = c.fetchall()
    c.execute('SELECT COUNT(*) FROM caught_balls WHERE user_id=?', (user_id,))
    total = c.fetchone()[0]
    conn.close()
    return rows, total

def get_ball_instance(ball_id):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT id, user_id, ball_name, caught_at, is_favorite, obtained_from FROM caught_balls WHERE id=?', (ball_id,))
    row = c.fetchone(); conn.close()
    return row

def get_last_ball(user_id):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT id, ball_name, caught_at FROM caught_balls WHERE user_id=? ORDER BY caught_at DESC LIMIT 1', (user_id,))
    row = c.fetchone(); conn.close()
    return row

def toggle_favorite(ball_id, user_id):
    """Toggles favorite. Returns new state (True/False) or None if not owner."""
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT is_favorite FROM caught_balls WHERE id=? AND user_id=?', (ball_id, user_id))
    row = c.fetchone()
    if not row:
        conn.close(); return None
    new_val = 0 if row[0] else 1
    c.execute('UPDATE caught_balls SET is_favorite=? WHERE id=?', (new_val, ball_id))
    conn.commit(); conn.close()
    return bool(new_val)

def transfer_ball(ball_id, from_user_id, to_user_id):
    """Move a ball instance to another user. Returns False if not owner."""
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT ball_name FROM caught_balls WHERE id=? AND user_id=?', (ball_id, from_user_id))
    row = c.fetchone()
    if not row:
        conn.close(); return False
    ball_name = row[0]
    c.execute('UPDATE caught_balls SET user_id=?, obtained_from=? WHERE id=?', (to_user_id, from_user_id, ball_id))
    # Update user_catches counts
    c.execute('UPDATE user_catches SET catch_count=catch_count-1 WHERE user_id=? AND ball_name=?', (from_user_id, ball_name))
    c.execute('DELETE FROM user_catches WHERE user_id=? AND ball_name=? AND catch_count<=0', (from_user_id, ball_name))
    c.execute('SELECT 1 FROM user_catches WHERE user_id=? AND ball_name=?', (to_user_id, ball_name))
    if c.fetchone():
        c.execute('UPDATE user_catches SET catch_count=catch_count+1 WHERE user_id=? AND ball_name=?', (to_user_id, ball_name))
    else:
        c.execute('INSERT INTO user_catches (user_id, ball_name, catch_count) VALUES (?,?,1)', (to_user_id, ball_name))
    c.execute('INSERT OR IGNORE INTO player_profiles (user_id) VALUES (?)', (to_user_id,))
    conn.commit(); conn.close()
    return True

def delete_ball_instance(ball_id, user_id):
    """Delete (sell) a ball instance. Returns ball_name or None if not owner."""
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT ball_name FROM caught_balls WHERE id=? AND user_id=?', (ball_id, user_id))
    row = c.fetchone()
    if not row:
        conn.close(); return None
    ball_name = row[0]
    c.execute('DELETE FROM caught_balls WHERE id=?', (ball_id,))
    c.execute('UPDATE user_catches SET catch_count=catch_count-1 WHERE user_id=? AND ball_name=?', (user_id, ball_name))
    c.execute('DELETE FROM user_catches WHERE user_id=? AND ball_name=? AND catch_count<=0', (user_id, ball_name))
    conn.commit(); conn.close()
    return ball_name

def count_user_balls(user_id):
    """Counts unique obtainable balls caught by a user."""
    conn = _conn(); c = conn.cursor()
    # Only count balls that exist in the 'balls' table
    c.execute('''
        SELECT COUNT(DISTINCT cb.ball_name) 
        FROM caught_balls cb
        JOIN balls b ON cb.ball_name = b.name
        WHERE cb.user_id=?
    ''', (user_id,))
    cnt = c.fetchone()[0]
    conn.close()
    return cnt

def get_total_catches():
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT COUNT(*) FROM caught_balls')
    row = c.fetchone(); conn.close()
    return row[0] if row else 0

# ── Player profile ────────────────────────────────────────────────────────────

def _ensure_profile(user_id):
    conn = _conn(); c = conn.cursor()
    c.execute('INSERT OR IGNORE INTO player_profiles (user_id) VALUES (?)', (user_id,))
    conn.commit(); conn.close()

def get_profile(user_id):
    _ensure_profile(user_id)
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT user_id, description, cosmic_dust, privacy, mention_policy, donation_policy FROM player_profiles WHERE user_id=?', (user_id,))
    row = c.fetchone(); conn.close()
    return row

def update_description(user_id, desc):
    _ensure_profile(user_id)
    conn = _conn(); c = conn.cursor()
    c.execute('UPDATE player_profiles SET description=? WHERE user_id=?', (desc, user_id))
    conn.commit(); conn.close()

def update_setting(user_id, field, value):
    _ensure_profile(user_id)
    allowed = {'privacy', 'mention_policy', 'donation_policy'}
    if field not in allowed: return
    conn = _conn(); c = conn.cursor()
    c.execute(f'UPDATE player_profiles SET {field}=? WHERE user_id=?', (value, user_id))
    conn.commit(); conn.close()

def add_cosmic_dust(user_id, amount):
    _ensure_profile(user_id)
    conn = _conn(); c = conn.cursor()
    c.execute('UPDATE player_profiles SET cosmic_dust=cosmic_dust+? WHERE user_id=?', (amount, user_id))
    conn.commit(); conn.close()

def get_cosmic_dust(user_id):
    _ensure_profile(user_id)
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT cosmic_dust FROM player_profiles WHERE user_id=?', (user_id,))
    row = c.fetchone(); conn.close()
    return row[0] if row else 0

def delete_player_data(user_id):
    conn = _conn(); c = conn.cursor()
    for tbl in ('caught_balls','user_catches','player_profiles','friends','blocks','user_achievements'):
        c.execute(f'DELETE FROM {tbl} WHERE user_id=?', (user_id,))
    conn.commit(); conn.close()

# ── Friends / Blocks ──────────────────────────────────────────────────────────

def add_friend(user_id, friend_id):
    conn = _conn(); c = conn.cursor()
    c.execute('INSERT OR IGNORE INTO friends VALUES (?,?)', (user_id, friend_id))
    conn.commit(); conn.close()

def remove_friend(user_id, friend_id):
    conn = _conn(); c = conn.cursor()
    c.execute('DELETE FROM friends WHERE user_id=? AND friend_id=?', (user_id, friend_id))
    conn.commit(); conn.close()

def get_friends(user_id):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT friend_id FROM friends WHERE user_id=?', (user_id,))
    rows = c.fetchall(); conn.close()
    return [r[0] for r in rows]

def add_block(user_id, blocked_id):
    conn = _conn(); c = conn.cursor()
    c.execute('INSERT OR IGNORE INTO blocks VALUES (?,?)', (user_id, blocked_id))
    conn.commit(); conn.close()

def remove_block(user_id, blocked_id):
    conn = _conn(); c = conn.cursor()
    c.execute('DELETE FROM blocks WHERE user_id=? AND blocked_id=?', (user_id, blocked_id))
    conn.commit(); conn.close()

def get_blocks(user_id):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT blocked_id FROM blocks WHERE user_id=?', (user_id,))
    rows = c.fetchall(); conn.close()
    return [r[0] for r in rows]

def is_blocked(user_id, target_id):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT 1 FROM blocks WHERE user_id=? AND blocked_id=?', (target_id, user_id))
    row = c.fetchone(); conn.close()
    return row is not None

# ── Achievements ──────────────────────────────────────────────────────────────

def get_all_achievements():
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT id, name, description, reward_dust FROM achievements')
    rows = c.fetchall(); conn.close()
    return rows

def get_user_achievement_ids(user_id):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT achievement_id FROM user_achievements WHERE user_id=?', (user_id,))
    rows = c.fetchall(); conn.close()
    return {r[0] for r in rows}

def award_achievement(user_id, achievement_id, reward_dust):
    _ensure_profile(user_id)
    conn = _conn(); c = conn.cursor()
    c.execute('INSERT OR IGNORE INTO user_achievements (user_id, achievement_id, earned_at) VALUES (?,?,?)',
              (user_id, achievement_id, datetime.utcnow().isoformat()))
    if c.rowcount:
        c.execute('UPDATE player_profiles SET cosmic_dust=cosmic_dust+? WHERE user_id=?', (reward_dust, user_id))
    conn.commit(); conn.close()
    return c.rowcount > 0

def check_and_award_achievements(user_id, guild=None):
    """Check all achievement conditions and award any unearned ones. Returns list of newly awarded achievement names."""
    all_achv = get_all_achievements()
    earned_ids = get_user_achievement_ids(user_id)
    newly_earned = []

    total_caught = count_user_balls(user_id)
    caught_types = {name for name, _ in get_user_catches(user_id)}
    all_ball_names = {b[0] for b in get_all_balls()}
    # Every ball currently in the balls table is part of the "Exploration" goal
    ukraine_set = all_ball_names

    conditions = {
        "First Steps":      total_caught >= 1,
        "Getting Started":  total_caught >= 10,
        "Collector":        total_caught >= 50,
        "Hoarder":          total_caught >= 100,
        "Ukraine Explorer": ukraine_set.issubset(caught_types),
        "Completionist":    all_ball_names.issubset(caught_types),
    }

    for achv_id, name, desc, reward in all_achv:
        if achv_id in earned_ids:
            continue
        if name in conditions and conditions[name]:
            awarded = award_achievement(user_id, achv_id, reward)
            if awarded:
                newly_earned.append((name, reward))

    return newly_earned

def create_achievement(name, description, reward_dust):
    conn = _conn(); c = conn.cursor()
    c.execute('INSERT OR IGNORE INTO achievements (name, description, reward_dust) VALUES (?,?,?)',
              (name, description, reward_dust))
    conn.commit(); conn.close()

# ── Trades ────────────────────────────────────────────────────────────────────

def get_active_trade(user_id):
    conn = _conn(); c = conn.cursor()
    c.execute('''SELECT id, initiator_id, receiver_id, status FROM trades
        WHERE (initiator_id=? OR receiver_id=?) AND status='pending' ORDER BY created_at DESC LIMIT 1''',
        (user_id, user_id))
    row = c.fetchone(); conn.close()
    return row

def create_trade(initiator_id, receiver_id):
    conn = _conn(); c = conn.cursor()
    c.execute('INSERT INTO trades (initiator_id, receiver_id, created_at) VALUES (?,?,?)',
              (initiator_id, receiver_id, datetime.utcnow().isoformat()))
    trade_id = c.lastrowid
    conn.commit(); conn.close()
    return trade_id

def add_trade_item(trade_id, owner_id, caught_ball_id):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT 1 FROM caught_balls WHERE id=? AND user_id=?', (caught_ball_id, owner_id))
    if not c.fetchone():
        conn.close(); return False
    c.execute('SELECT 1 FROM trade_items WHERE trade_id=? AND caught_ball_id=?', (trade_id, caught_ball_id))
    if c.fetchone():
        conn.close(); return False
    c.execute('INSERT INTO trade_items (trade_id, owner_id, caught_ball_id) VALUES (?,?,?)',
              (trade_id, owner_id, caught_ball_id))
    conn.commit(); conn.close()
    return True

def remove_trade_item(trade_id, owner_id, caught_ball_id):
    conn = _conn(); c = conn.cursor()
    c.execute('DELETE FROM trade_items WHERE trade_id=? AND owner_id=? AND caught_ball_id=?',
              (trade_id, owner_id, caught_ball_id))
    conn.commit(); conn.close()

def get_trade_items(trade_id):
    conn = _conn(); c = conn.cursor()
    c.execute('''SELECT ti.owner_id, ti.caught_ball_id, cb.ball_name
        FROM trade_items ti JOIN caught_balls cb ON cb.id=ti.caught_ball_id
        WHERE ti.trade_id=?''', (trade_id,))
    rows = c.fetchall(); conn.close()
    return rows

def complete_trade(trade_id):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT initiator_id, receiver_id FROM trades WHERE id=? AND status=?', (trade_id, 'pending'))
    row = c.fetchone()
    if not row:
        conn.close(); return False
    initiator_id, receiver_id = row
    items = get_trade_items(trade_id)
    for owner_id, ball_id, ball_name in items:
        new_owner = receiver_id if owner_id == initiator_id else initiator_id
        c.execute('UPDATE caught_balls SET user_id=?, obtained_from=? WHERE id=?', (new_owner, owner_id, ball_id))
        c.execute('UPDATE user_catches SET catch_count=catch_count-1 WHERE user_id=? AND ball_name=?', (owner_id, ball_name))
        c.execute('DELETE FROM user_catches WHERE user_id=? AND ball_name=? AND catch_count<=0', (owner_id, ball_name))
        c.execute('SELECT 1 FROM user_catches WHERE user_id=? AND ball_name=?', (new_owner, ball_name))
        if c.fetchone():
            c.execute('UPDATE user_catches SET catch_count=catch_count+1 WHERE user_id=? AND ball_name=?', (new_owner, ball_name))
        else:
            c.execute('INSERT INTO user_catches (user_id, ball_name, catch_count) VALUES (?,?,1)', (new_owner, ball_name))
    c.execute("UPDATE trades SET status='completed' WHERE id=?", (trade_id,))
    conn.commit(); conn.close()
    return True

def cancel_trade(trade_id):
    conn = _conn(); c = conn.cursor()
    c.execute("UPDATE trades SET status='cancelled' WHERE id=?", (trade_id,))
    conn.commit(); conn.close()

def get_trade_history(user_id, limit=10):
    conn = _conn(); c = conn.cursor()
    c.execute('''SELECT id, initiator_id, receiver_id, status, created_at FROM trades
        WHERE (initiator_id=? OR receiver_id=?) AND status!='pending'
        ORDER BY created_at DESC LIMIT ?''', (user_id, user_id, limit))
    rows = c.fetchall(); conn.close()
    return rows

def get_leaderboard(limit=10):
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT user_id, COUNT(*) as cnt FROM caught_balls GROUP BY user_id ORDER BY cnt DESC LIMIT ?', (limit,))
    rows = c.fetchall(); conn.close()
    return rows

# ── Crafting Recipes ──────────────────────────────────────────────────────────

def add_recipe(result_name, ingredient_list, sunflower_cost=0):
    """
    ingredient_list: list of strings (ball names)
    """
    ingredients_str = ",".join(sorted([i.strip() for i in ingredient_list]))
    conn = _conn(); c = conn.cursor()
    c.execute('INSERT INTO crafting_recipes (result_name, ingredients, sunflower_cost) VALUES (?,?,?)',
              (result_name, ingredients_str, sunflower_cost))
    conn.commit(); conn.close()

def get_all_recipes():
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT id, result_name, ingredients, sunflower_cost FROM crafting_recipes ORDER BY result_name ASC')
    rows = c.fetchall(); conn.close()
    return rows

def delete_recipe(recipe_id):
    conn = _conn(); c = conn.cursor()
    c.execute('DELETE FROM crafting_recipes WHERE id=?', (recipe_id,))
    conn.commit(); conn.close()

def find_recipe_by_ingredients(ingredient_list):
    """
    ingredient_list: list of strings (ball names)
    Returns (result_name, sunflower_cost) or None
    """
    ingredients_str = ",".join(sorted([i.strip() for i in ingredient_list]))
    conn = _conn(); c = conn.cursor()
    c.execute('SELECT result_name, sunflower_cost FROM crafting_recipes WHERE ingredients=?', (ingredients_str,))
    row = c.fetchone(); conn.close()
    return row

def get_admin_stats():
    conn = _conn(); c = conn.cursor()
    
    # Total unique ball types
    c.execute('SELECT COUNT(*) FROM balls')
    total_types = c.fetchone()[0]
    
    # Total ball instances ever caught
    c.execute('SELECT COUNT(*) FROM caught_balls')
    total_instances = c.fetchone()[0]
    
    # Total registered players (with profiles)
    c.execute('SELECT COUNT(*) FROM player_profiles')
    total_players = c.fetchone()[0]
    
    # Total Sunflowers in circulation
    c.execute('SELECT SUM(cosmic_dust) FROM player_profiles')
    total_sunflowers = c.fetchone()[0] or 0
    
    # Total recipes
    c.execute('SELECT COUNT(*) FROM crafting_recipes')
    total_recipes = c.fetchone()[0]
    
    conn.close()
    return {
        "types": total_types,
        "instances": total_instances,
        "players": total_players,
        "sunflowers": total_sunflowers,
        "recipes": total_recipes
    }

def get_art_stats():
    from balls_data import resolve_ball_image
    all_balls = get_all_balls()
    
    stats = {
        "balls": [],
        "flags": [],
        "placeholders": []
    }
    
    for b in all_balls:
        name = b[0]
        path, needs_art, is_placeholder = resolve_ball_image(name)
        
        if is_placeholder:
            stats["placeholders"].append(name)
        elif needs_art:
            stats["flags"].append(name)
        else:
            stats["balls"].append(name)
            
    return stats
