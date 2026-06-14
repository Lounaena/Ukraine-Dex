# 🇺🇦 UkraineDex

UkraineDex is a premium, feature-rich Discord bot and interactive web dashboard designed for collecting, trading, and managing unique virtual collectible cards ("UkraineBalls"). The project comprises a robust, asynchronous Python-based Discord bot and a real-time React + Express-powered web admin panel.

---

> [!CAUTION]
> ### 🛡️ Important Trademark & Rebranding Notice
> Under Section 7(c) of the GNU Affero General Public License, Version 3 (AGPL-3.0), the name **"UkraineDex"**, associated logos, graphics, and card designs contained within the `Balls/` directory are **not** granted for commercial use or public redeployment under the original name.
>
> If you host, fork, or distribute a public instance of this software, you **MUST**:
> 1. **Rename** the bot, dashboard, and all user-facing references to an entirely different name.
> 2. **Replace** default logos, visual branding, and graphics with your own custom-designed assets.
> 3. **Avoid** representing your modified clone as the official "UkraineDex" service.

---

## ✨ Features

* **🎭 Automated Card Spawning**: Weighted-random card spawns triggered by chat activity, utilizing a configurable global spawn modifier ($S$).
* **🖼️ Dynamic Card Generation**: Combines backgrounds, borders, and character artwork on-the-fly with missing artwork fallbacks.
* **📈 Real-Time Web Dashboard**: A modern React-based admin panel built with Vite, serving live database stats, bot process health (uptime, CPU, memory), and interactive controls.
* **👑 Game Master Controls**: Trigger spawns, send global announcements, adjust spawn modifiers, ban users, give cosmic dust, and manage card recipes directly from the dashboard API or interface.
* **🤝 Trading & Economy**: Secure in-chat player trading mechanics, collections tracking (`ua.dex`), progression completion tracking, achievements system, and profile customization using "Cosmic Dust".

---

## 📐 System Architecture

UkraineDex operates as a two-service system coordinated by PM2:

```mermaid
graph TD
    A[Discord Client] -->|"Slash Commands & Interactions"| B["Discord Bot (Python / discord.py)"]
    B -->|"Reads & Writes"| C["Database (SQLite / settings.db)"]
    B -->|"Internal API (Port 3001)"| D["Dashboard Backend (Node.js / Express)"]
    D -->|"Reads"| C
    D -->|"Serves static files"| E["Dashboard Frontend (React / Vite)"]
    F[Administrator] -->|"HTTP Requests & Web UI"| E
```

1. **Discord Bot (Python)**: High-performance, asynchronous bot using `discord.py` for bot interactions, and an embedded `aiohttp` web server (on port `3001`) to handle administrative API commands from the web dashboard.
2. **Web Dashboard Backend (Node.js / Express)**: Connects to the SQLite database `settings.db` in read-only mode to retrieve statistics safely, and proxies control action commands to the Discord bot over the internal API.
3. **Web Dashboard Frontend (React / Vite)**: Clean, high-performance Single Page Application (SPA) compiled into the Express static directories.

---

## 🚀 Installation & Configuration

### Prerequisites
* **Python 3.10+**
* **Node.js 18+**
* **PM2** (For production deployment)

---

### Step 1: Clone the Repository
```bash
git clone https://github.com/yourusername/rebranded-bot-name.git
cd rebranded-bot-name
```

---

### Step 2: Configure Environment Variables

1. Navigate to the `bot` folder.
2. Copy the `.env.example` file and rename it to `.env`:
   ```bash
   cp bot/.env.example bot/.env
   ```
3. Open `bot/.env` and configure your credentials:
   - `DISCORD_TOKEN`: Your Discord Bot Token obtained from the [Discord Developer Portal](https://discord.com/developers/applications).
   - `ADMIN_IDS`: A comma-separated list of Discord User IDs designated as bot administrators.

---

### Step 3: Install Bot Dependencies
Ensure Python is installed and running in your terminal, then install requirements:
```bash
pip install -r requirements.txt
```

---

### Step 4: Install Dashboard Dependencies
Navigate to the dashboard directory and install package requirements:
```bash
cd dashboard
npm install
```

---

## 💻 Running the Application

### Option A: Production Deployment (Recommended)
We utilize PM2 to run and monitor both the Discord bot and web dashboard services simultaneously.

1. Ensure the frontend is built:
   ```bash
   cd dashboard
   npm run build
   cd ..
   ```
2. Start both services via PM2 at the root directory:
   ```bash
   pm2 start ecosystem.config.js
   ```

You can monitor process statuses, logs, and resource usage with:
```bash
pm2 status
pm2 logs
```

---

### Option B: Development Run (Separate Services)

#### 1. Run the Bot Backend
From the root directory:
```bash
python app.py
```
*(This starts the Python Discord bot and launches its integrated admin HTTP server on `http://127.0.0.1:3001`)*

#### 2. Run the Dashboard Developer Server
For development with Hot Module Replacement (HMR) for frontend edits:
```bash
cd dashboard
npm run dev
```
*(Runs the Vite development server, usually on `http://localhost:5173`)*

#### 3. Run the Dashboard Backend API
To serve the backend dashboard APIs and PM2 listeners:
```bash
cd dashboard
npm start
```
*(Runs the Express server on `http://localhost:3000`)*

---

## 🛠️ Project Structure
```
UkraineDex/
├── app.py                  # Entrypoint runner script for python bot
├── ecosystem.config.js     # PM2 Process Manager Configuration
├── package.json            # Root Node description file
├── requirements.txt        # Python pip dependencies
├── settings.db             # SQLite local database (Auto-generated on launch)
├── Balls/                  # Collection of card and visual assets
│   ├── Cherkasy.png
│   └── Placeholder/
│       └── Placeholder.png
├── bot/                    # Asynchronous Discord Bot Code
│   ├── .env.example        # Environment variable template
│   ├── main.py             # Main bot engine & API server
│   ├── database.py         # DB connection & sqlite queries
│   ├── commands.py         # Standard commands & Slash Commands registrations
│   ├── cogs/               # Modular bot categories (trading, player, achievements)
│   └── temp/               # Ephemeral cards rendering directory
└── dashboard/              # React Admin Panel App
    ├── server.js           # Express Backend API proxying and stats serve
    ├── package.json        # Node.js dependencies configuration
    ├── index.html          # Web template entrypoint
    ├── src/                # React components & UI code
    └── dist/               # Production-built bundle (Ignored in Git)
```

---

## 📄 License
This project is licensed under the **GNU Affero General Public License, Version 3 (AGPL-3.0)**. See the [LICENSE](LICENSE) file for the full text, which includes trademark and branding limitations.
