import React, { useState, useEffect } from 'react';
import { 
  Activity, 
  Users, 
  Target, 
  Cpu, 
  Database, 
  RefreshCw, 
  Square, 
  Play, 
  TrendingUp, 
  Award,
  History,
  LayoutDashboard,
  MessageSquare
} from 'lucide-react';
import { 
  BarChart, 
  Bar, 
  XAxis, 
  YAxis, 
  Tooltip, 
  ResponsiveContainer,
  Cell
} from 'recharts';
import GameMasterPanel from './GameMasterPanel';
import CataloguePanel from './CataloguePanel';

function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [stats, setStats] = useState(null);
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [guilds, setGuilds] = useState([]);
  const [selectedGuild, setSelectedGuild] = useState('');
  const [selectedChannel, setSelectedChannel] = useState('');
  const [messageContent, setMessageContent] = useState('');
  const [sending, setSending] = useState(false);

  const fetchData = async (silent = false) => {
    if (!silent) setRefreshing(true);
    try {
      const [statsRes, statusRes, guildsRes] = await Promise.all([
        fetch('/api/stats'),
        fetch('/api/status'),
        fetch('/api/bot/guilds').catch(() => null)
      ]);
      const statsData = await statsRes.json();
      const statusData = await statusRes.json();
      
      let guildsData = guilds;
      if (guildsRes && guildsRes.ok) {
        guildsData = await guildsRes.json();
        setGuilds(guildsData);
      }
      
      setStats(statsData);
      setStatus(statusData.bot);
    } catch (err) {
      console.error('Fetch error:', err);
    } finally {
      setLoading(false);
      if (!silent) setRefreshing(false);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(() => fetchData(true), 250); // Auto refresh every 250ms silently
    return () => clearInterval(interval);
  }, []);

  const handleControl = async (action) => {
    if (!confirm(`Are you sure you want to ${action} the bot?`)) return;
    try {
      await fetch('/api/control', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action })
      });
      fetchData();
    } catch (err) {
      alert(`Control error: ${err.message}`);
    }
  };

  const handleSendMessage = async () => {
    if (!selectedChannel || !messageContent.trim()) {
      alert("Please select a channel and enter a message.");
      return;
    }
    setSending(true);
    try {
      const res = await fetch('/api/bot/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ channel_id: selectedChannel, message: messageContent })
      });
      const data = await res.json();
      if (data.success) {
        setMessageContent('');
        alert("Message sent successfully!");
      } else {
        alert("Failed to send: " + data.error);
      }
    } catch (err) {
      alert("Error sending message: " + err.message);
    } finally {
      setSending(false);
    }
  };

  const currentChannels = guilds.find(g => g.id === selectedGuild)?.channels || [];

  if (loading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100vh', background: '#0a0c10', color: '#8b949e' }}>
        <div style={{ textAlign: 'center' }}>
          <RefreshCw className="spin" size={48} style={{ marginBottom: '16px' }} />
          <div style={{ letterSpacing: '2px', fontWeight: 600 }}>INITIALIZING UKRAINEDEX CONSOLE</div>
        </div>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: '1400px', margin: '0 auto', paddingBottom: '40px' }}>
      {/* Header */}
      <header style={{ 
        padding: '32px 24px', 
        display: 'flex', 
        justifyContent: 'space-between', 
        alignItems: 'center' 
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <div className="glass" style={{ padding: '12px', borderRadius: '12px', background: 'var(--primary-blue)' }}>
            <LayoutDashboard size={24} color="white" />
          </div>
          <div>
            <h1 style={{ fontSize: '1.5rem', fontWeight: 800 }}>UkraineDex <span style={{ color: 'var(--primary-yellow)' }}>Console</span></h1>
            <p className="stat-label" style={{ fontSize: '0.7rem' }}>Production Node Manager v1.0</p>
          </div>
        </div>
        <div style={{ display: 'flex', gap: '12px' }}>
          <button 
            className="premium-btn glass" 
            onClick={() => fetchData(false)}
            disabled={refreshing}
            style={{ color: 'var(--text-main)' }}
          >
            <RefreshCw size={18} className={refreshing ? 'spin' : ''} />
            {refreshing ? 'Updating...' : 'Refresh'}
          </button>
        </div>
      </header>

      {/* TAB NAVIGATION */}
      <div style={{ display: 'flex', gap: '8px', marginBottom: '24px', overflowX: 'auto', paddingBottom: '8px' }}>
        {['overview', 'communications', 'gm', 'catalogue'].map(tab => (
          <button 
            key={tab}
            className={`premium-btn ${activeTab === tab ? 'btn-primary' : 'glass'}`}
            style={{ textTransform: 'capitalize', padding: '12px 24px', flex: '1 1 auto', whiteSpace: 'nowrap' }}
            onClick={() => setActiveTab(tab)}
          >
            {tab === 'gm' ? 'Game Master' : tab}
          </button>
        ))}
      </div>

      {activeTab === 'overview' && (
        <>
          {/* Grid: Bot Health & Controls */}
          <div className="dashboard-grid">
            {/* Status Card */}
            <div className="glass stat-card animate-in" style={{ gridColumn: 'span 2' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div>
                  <div className="stat-label">Bot Health Instance</div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginTop: '8px' }}>
                    <div style={{ 
                      width: '12px', 
                      height: '12px', 
                      borderRadius: '50%', 
                      background: status?.status === 'online' ? 'var(--success)' : 'var(--danger)',
                      boxShadow: status?.status === 'online' ? '0 0 10px var(--success)' : 'none'
                    }}></div>
                    <h2 style={{ fontSize: '2rem', textTransform: 'capitalize' }}>{status?.status || 'Offline'}</h2>
                  </div>
                </div>
                <div style={{ display: 'flex', gap: '8px' }}>
                  {status?.status !== 'online' ? (
                    <button 
                      className="premium-btn btn-success" 
                      onClick={() => handleControl('start')}
                      title="Start Bot"
                      style={{ background: 'var(--success)' }}
                    >
                      <Play size={18} fill="currentColor" /> Start Bot
                    </button>
                  ) : (
                    <>
                      <button 
                        className="premium-btn btn-primary" 
                        onClick={() => handleControl('restart')}
                        title="Restart Bot"
                      >
                        <RefreshCw size={18} /> Restart
                      </button>
                      <button 
                        className="premium-btn btn-danger" 
                        onClick={() => handleControl('stop')}
                        title="Emergency Stop"
                      >
                        <Square size={18} fill="currentColor" /> Stop
                      </button>
                    </>
                  )}
                </div>
              </div>
              
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '16px', marginTop: '24px' }}>
                <div className="glass" style={{ padding: '16px', textAlign: 'center' }}>
                  <div className="stat-label">CPU</div>
                  <div style={{ fontSize: '1.2rem', fontWeight: 700, marginTop: '4px' }}>{status?.cpu || 0}%</div>
                </div>
                <div className="glass" style={{ padding: '16px', textAlign: 'center' }}>
                  <div className="stat-label">Memory</div>
                  <div style={{ fontSize: '1.2rem', fontWeight: 700, marginTop: '4px' }}>{status?.memory || 0}MB</div>
                </div>
                <div className="glass" style={{ padding: '16px', textAlign: 'center' }}>
                  <div className="stat-label">Uptime</div>
                  <div style={{ fontSize: '1.2rem', fontWeight: 700, marginTop: '4px' }}>{status?.uptime || 0}m</div>
                </div>
                <div className="glass" style={{ padding: '16px', textAlign: 'center' }}>
                  <div className="stat-label">Restarts</div>
                  <div style={{ fontSize: '1.2rem', fontWeight: 700, marginTop: '4px' }}>{status?.restarts || 0}</div>
                </div>
              </div>
            </div>

            {/* Total Catches Card */}
            <div className="glass stat-card animate-in" style={{ animationDelay: '0.1s' }}>
              <div className="stat-label">Total Catches</div>
              <div className="stat-value">{stats?.totalInstances.toLocaleString() || 0}</div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '4px', color: 'var(--success)', fontSize: '0.9rem' }}>
                <TrendingUp size={16} />
                <span>Lifetime total</span>
              </div>
            </div>
          </div>

          {/* Grid: Database Insights */}
          <div className="dashboard-grid" style={{ marginTop: '-24px' }}>
            <div className="glass stat-card animate-in" style={{ animationDelay: '0.2s' }}>
              <div className="stat-label">Registered Players</div>
              <div className="stat-value">{stats?.totalPlayers.toLocaleString() || 0}</div>
              <Users size={24} color="var(--primary-blue)" style={{ position: 'absolute', right: '24px', top: '24px' }} />
            </div>

            <div className="glass stat-card animate-in" style={{ animationDelay: '0.3s' }}>
              <div className="stat-label">Sunflowers in Economy</div>
              <div className="stat-value">{Math.round(stats?.totalSunflowers || 0).toLocaleString()}</div>
              <Database size={24} color="var(--primary-yellow)" style={{ position: 'absolute', right: '24px', top: '24px' }} />
            </div>

            <div className="glass stat-card animate-in" style={{ animationDelay: '0.4s' }}>
              <div className="stat-label">Ball Variations</div>
              <div className="stat-value">{stats?.totalTypes || 0}</div>
              <Target size={24} color="var(--success)" style={{ position: 'absolute', right: '24px', top: '24px' }} />
            </div>
          </div>

          {/* Main Content Area */}
          <div className="dashboard-grid" style={{ marginTop: '-24px' }}>
            {/* Top Players Chart */}
            <div className="glass animate-in" style={{ padding: '24px', animationDelay: '0.5s', gridColumn: 'span 2' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '24px' }}>
                <Award color="var(--primary-yellow)" />
                <h3 className="stat-label">Collector Leaderboard (Top 5)</h3>
              </div>
              <div style={{ height: '300px', width: '100%' }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stats?.topPlayers || []}>
                    <XAxis 
                      dataKey="user_id" 
                      stroke="var(--text-muted)" 
                      fontSize={10} 
                      tickFormatter={(val) => `ID...${val.toString().slice(-4)}`}
                    />
                    <YAxis stroke="var(--text-muted)" fontSize={12} />
                    <Tooltip 
                      contentStyle={{ background: 'var(--bg-dark)', border: '1px solid var(--border-color)', borderRadius: '8px' }}
                      cursor={{ fill: 'rgba(255,255,255,0.05)' }}
                    />
                    <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                      {(stats?.topPlayers || []).map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={index === 0 ? 'var(--primary-yellow)' : 'var(--primary-blue)'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Recent Activity */}
            <div className="glass animate-in" style={{ padding: '24px', animationDelay: '0.6s' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '24px' }}>
                <History color="var(--text-muted)" />
                <h3 className="stat-label">Live Activity Feed</h3>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                {(stats?.recentCatches || []).map((catchItem, i) => (
                  <div key={i} style={{ 
                    padding: '12px', 
                    borderBottom: i < 4 ? '1px solid var(--border-color)' : 'none',
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center'
                  }}>
                    <div>
                      <div style={{ fontWeight: 600 }}>{catchItem.ball_name}</div>
                      <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                        {new Date(catchItem.caught_at).toLocaleTimeString()}
                      </div>
                    </div>
                    <div className="glass" style={{ padding: '4px 8px', fontSize: '0.7rem', color: 'var(--success)' }}>
                      CAUGHT
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}

      {activeTab === 'communications' && (
        <>
          {/* Communications Control */}
          <div className="dashboard-grid" style={{ marginTop: '-24px' }}>
            <div className="glass animate-in" style={{ padding: '24px', animationDelay: '0.7s', gridColumn: '1 / -1' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '24px' }}>
              <MessageSquare color="var(--primary-blue)" />
              <h3 className="stat-label">Communications Control</h3>
            </div>
            
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '24px' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                <div>
                  <label className="stat-label" style={{ display: 'block', marginBottom: '8px' }}>Target Server</label>
                  <select 
                    className="glass" 
                    style={{ width: '100%', padding: '12px', color: 'var(--text-main)', border: '1px solid var(--border-color)', borderRadius: '8px', outline: 'none' }}
                    value={selectedGuild}
                    onChange={(e) => { setSelectedGuild(e.target.value); setSelectedChannel(''); }}
                  >
                    <option value="" style={{ color: 'black' }}>Select a Server...</option>
                    {guilds.map(g => (
                      <option key={g.id} value={g.id} style={{ color: 'black' }}>{g.name}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="stat-label" style={{ display: 'block', marginBottom: '8px' }}>Target Channel</label>
                  <select 
                    className="glass" 
                    style={{ width: '100%', padding: '12px', color: 'var(--text-main)', border: '1px solid var(--border-color)', borderRadius: '8px', outline: 'none' }}
                    value={selectedChannel}
                    onChange={(e) => setSelectedChannel(e.target.value)}
                    disabled={!selectedGuild}
                  >
                    <option value="" style={{ color: 'black' }}>Select a Channel...</option>
                    {currentChannels.map(c => (
                      <option key={c.id} value={c.id} style={{ color: 'black' }}>#{c.name}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                <div>
                  <label className="stat-label" style={{ display: 'block', marginBottom: '8px' }}>Message Content</label>
                  <textarea 
                    className="glass" 
                    style={{ width: '100%', height: '120px', padding: '12px', color: 'var(--text-main)', border: '1px solid var(--border-color)', borderRadius: '8px', outline: 'none', resize: 'none' }}
                    placeholder="Enter message to send as the bot..."
                    value={messageContent}
                    onChange={(e) => setMessageContent(e.target.value)}
                  />
                </div>
                <button 
                  className="premium-btn btn-primary" 
                  style={{ alignSelf: 'flex-end', opacity: sending ? 0.7 : 1 }}
                  onClick={handleSendMessage}
                  disabled={sending}
                >
                  {sending ? 'Sending...' : 'Dispatch Message'}
                </button>
              </div>
            </div>
          </div>
        </div>
      </>
    )}

      {activeTab === 'gm' && <GameMasterPanel guilds={guilds} />}
      {activeTab === 'catalogue' && <CataloguePanel />}

      <style>{`
        .spin { animation: rotation 2s infinite linear; }
        @keyframes rotation { from { transform: rotate(0deg); } to { transform: rotate(359deg); } }
      `}</style>
    </div>
  );
}

export default App;
