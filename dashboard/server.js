import express from 'express';
import betterSqlite3 from 'better-sqlite3';
import pm2 from 'pm2';
import cors from 'cors';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const app = express();
const port = process.env.PORT || 3000;
const dbPath = process.env.DB_PATH || path.join(__dirname, '../settings.db');

app.use(cors());
app.use(express.json());

// Serve static files from the Vite build directory
app.use(express.static(path.join(__dirname, 'dist')));

// Database connection
let db;
try {
    db = new betterSqlite3(dbPath, { readonly: true });
    console.log(`Connected to database at ${dbPath}`);
} catch (err) {
    console.error('Failed to connect to database:', err.message);
}

// Helper to get stats from DB
const getBotStats = () => {
    try {
        const stats = {
            totalTypes: db.prepare('SELECT COUNT(*) as count FROM balls').get().count,
            totalInstances: db.prepare('SELECT COUNT(*) as count FROM caught_balls').get().count,
            totalPlayers: db.prepare('SELECT COUNT(*) as count FROM player_profiles').get().count,
            totalSunflowers: db.prepare('SELECT SUM(cosmic_dust) as sum FROM player_profiles').get().sum || 0,
            topPlayers: db.prepare('SELECT user_id, COUNT(*) as count FROM caught_balls GROUP BY user_id ORDER BY count DESC LIMIT 5').all(),
            recentCatches: db.prepare('SELECT ball_name, caught_at FROM caught_balls ORDER BY caught_at DESC LIMIT 5').all()
        };
        return stats;
    } catch (err) {
        console.error('Database query error:', err);
        return null;
    }
};

// API Endpoints
app.get('/api/stats', (req, res) => {
    const stats = getBotStats();
    if (stats) {
        res.json(stats);
    } else {
        res.status(500).json({ error: 'Failed to fetch stats' });
    }
});

app.get('/api/status', (req, res) => {
    pm2.connect((err) => {
        if (err) {
            return res.status(500).json({ error: 'PM2 connect error' });
        }
        pm2.list((err, list) => {
            pm2.disconnect();
            if (err) {
                return res.status(500).json({ error: 'PM2 list error' });
            }
            const botProcess = list.find(p => p.name === 'ukrainedex-bot');
            res.json({
                bot: botProcess ? {
                    name: botProcess.name,
                    status: botProcess.pm2_env.status,
                    cpu: botProcess.monit.cpu,
                    memory: Math.round(botProcess.monit.memory / 1024 / 1024),
                    uptime: Math.round((Date.now() - botProcess.pm2_env.pm_uptime) / 1000 / 60), // in minutes
                    restarts: botProcess.pm2_env.restart_time
                } : null
            });
        });
    });
});

app.post('/api/control', (req, res) => {
    const { action } = req.body;
    if (!['restart', 'stop', 'start'].includes(action)) {
        return res.status(400).json({ error: 'Invalid action' });
    }

    pm2.connect((err) => {
        if (err) {
            return res.status(500).json({ error: 'PM2 connect error' });
        }
        
        const target = 'ukrainedex-bot';
        const pm2Action = action === 'restart' ? pm2.restart : (action === 'stop' ? pm2.stop : pm2.start);

        pm2Action.call(pm2, target, (err) => {
            pm2.disconnect();
            if (err) {
                return res.status(500).json({ error: `PM2 ${action} error` });
            }
            res.json({ success: true, action });
        });
    });
});
app.get('/api/bot/guilds', async (req, res) => {
    try {
        const response = await fetch('http://127.0.0.1:3001/guilds');
        if (!response.ok) throw new Error('Internal Bot API Error');
        const data = await response.json();
        res.json(data);
    } catch (err) {
        res.status(500).json({ error: 'Failed to fetch guilds from bot' });
    }
});

app.post('/api/bot/send', async (req, res) => {
    try {
        const response = await fetch('http://127.0.0.1:3001/send', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(req.body)
        });
        if (!response.ok) throw new Error('Internal Bot API Error');
        const data = await response.json();
        res.json(data);
    } catch (err) {
        res.status(500).json({ error: 'Failed to send message via bot' });
    }
});
// Dynamic Proxy for all Game Master endpoints
app.use('/api/gm', async (req, res) => {
    try {
        const url = `http://127.0.0.1:3001/api/gm${req.url}`;
        const options = {
            method: req.method,
            headers: { 'Content-Type': 'application/json' }
        };
        if (req.method !== 'GET' && req.method !== 'HEAD') {
            options.body = JSON.stringify(req.body);
        }
        const response = await fetch(url, options);
        if (!response.ok) throw new Error('Internal Bot API Error');
        const data = await response.json();
        res.json(data);
    } catch (err) {
        res.status(500).json({ error: 'Failed to communicate with bot GM API' });
    }
});

// For any other request, serve index.html (SPA routing)
app.get('*', (req, res) => {
    res.sendFile(path.join(__dirname, 'dist/index.html'));
});

app.listen(port, () => {
    console.log(`Dashboard backend listening at http://localhost:${port}`);
});
