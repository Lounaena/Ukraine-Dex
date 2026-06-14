import time
import random

class Spawner:
    def __init__(self):
        # guild_id: {
        #   'count': int,
        #   'last_spawn': float,
        #   'spam_counter': int,
        #   'extra_cooldown': int,
        #   'pending_spawn': bool
        # }
        self.guilds = {}

    def _get_guild_data(self, guild_id):
        if guild_id not in self.guilds:
            self.guilds[guild_id] = {
                'count': 0,
                'last_spawn': 0,
                'spam_counter': 0,
                'extra_cooldown': 0,
                'pending_spawn': False
            }
        return self.guilds[guild_id]

    def process_message(self, guild_id):
        """
        Increments the message count for a guild and checks if a ball should spawn.
        Returns: (bool should_spawn, int current_threshold)
        """
        data = self._get_guild_data(guild_id)
        data['count'] += 1
        
        now = time.time()
        base_cooldown = 360  # 6 minutes
        total_cooldown = base_cooldown + data['extra_cooldown']
        
        time_since_spawn = now - data['last_spawn']
        in_cooldown = time_since_spawn < total_cooldown
        
        # 1. Check if we have a pending spawn that should trigger now that cooldown is over
        if not in_cooldown and data['pending_spawn']:
            data['pending_spawn'] = False
            data['count'] = 0
            data['last_spawn'] = now
            # Reset intensity since it was a natural wait
            data['spam_counter'] = 0
            data['extra_cooldown'] = 0
            return True, 25

        # 2. Determine thresholds
        if in_cooldown:
            if data['spam_counter'] >= 5:
                threshold = random.randint(200, 250)
            else:
                threshold = random.randint(125, 150)
            
            # If we reach the standard 25 messages during cooldown, mark as pending
            if data['count'] >= 25:
                data['pending_spawn'] = True
        else:
            threshold = 25
            # Gradually decay if inactive
            if time_since_spawn > total_cooldown * 2:
                data['spam_counter'] = 0
                data['extra_cooldown'] = 0

        # 3. Check for immediate spawn (either naturally or hitting the high threshold)
        if data['count'] >= threshold:
            data['count'] = 0
            data['last_spawn'] = now
            data['pending_spawn'] = False # Clear pending since we are spawning now
            
            if in_cooldown:
                data['spam_counter'] += 1
                if data['spam_counter'] >= 5:
                    data['extra_cooldown'] += 120
            else:
                data['spam_counter'] = 0
                data['extra_cooldown'] = 0
                
            return True, threshold
        
        return False, threshold

# Singleton instance
spawner_manager = Spawner()
