module.exports = {
  apps: [
    {
      name: 'ukrainedex-bot',
      script: './bot/main.py',
      interpreter: 'python',
      watch: false,
      max_memory_restart: '1G',
      env: {
        NODE_ENV: 'development',
      },
      env_production: {
        NODE_ENV: 'production',
      }
    },
    {
      name: 'ukrainedex-dashboard',
      script: './dashboard/server.js',
      watch: ['./dashboard/server.js'],
      env: {
        PORT: 3000,
        DB_PATH: './settings.db'
      }
    }
  ],
};
