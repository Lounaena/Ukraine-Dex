import os
import sys
import runpy

# Resolve the absolute path to the bot directory
root_dir = os.path.dirname(os.path.abspath(__file__))
bot_dir = os.path.join(root_dir, 'bot')

# Change the current working directory to the bot folder
os.chdir(bot_dir)

# Add the bot folder to the system path so Python can find the internal modules
sys.path.insert(0, bot_dir)

# Run the main.py script as if it was executed directly
runpy.run_path('main.py', run_name='__main__')
