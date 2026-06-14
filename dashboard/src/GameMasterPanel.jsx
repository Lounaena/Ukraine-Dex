import React, { useState, useEffect } from 'react';
import { Settings, Zap, Globe, Package, Ban, ShieldAlert, FileEdit, Dna, Power } from 'lucide-react';

export default function GameMasterPanel({ guilds }) {
  const [spawnMod, setSpawnMod] = useState(1.0);
  const [announceMsg, setAnnounceMsg] = useState('');
  const [giveDustId, setGiveDustId] = useState('');
  const [giveDustAmt, setGiveDustAmt] = useState(0);
  const [balls, setBalls] = useState([]);
  const [grantBallId, setGrantBallId] = useState('');
  const [grantBallName, setGrantBallName] = useState('');
  const [banUserId, setBanUserId] = useState('');
  
  const [newBallName, setNewBallName] = useState('');
  const [newBallRarity, setNewBallRarity] = useState(10);
  const [serverToggles, setServerToggles] = useState([]);

  // Force spawn state
  const [forceGuild, setForceGuild] = useState('');
  const [forceChannel, setForceChannel] = useState('');
  const [forceBall, setForceBall] = useState('');

  const fetchGMData = async () => {
    try {
      const [modRes, ballsRes, togglesRes] = await Promise.all([
        fetch('/api/gm/spawn_modifier'),
        fetch('/api/gm/balls'),
        fetch('/api/gm/server_toggles')
      ]);
      const mod = await modRes.json();
      setSpawnMod(mod.spawn_modifier);
      setBalls(await ballsRes.json());
      setServerToggles(await togglesRes.json());
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    fetchGMData();
    const intv = setInterval(fetchGMData, 5000);
    return () => clearInterval(intv);
  }, []);

  const handlePost = async (url, body, successMsg) => {
    try {
      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const data = await res.json();
      if (data.success) {
        alert(successMsg || "Success!");
        fetchGMData();
      } else {
        alert("Error: " + data.error);
      }
    } catch (e) {
      alert("Network Error: " + e.message);
    }
  };

  return (
    <div className="dashboard-grid" style={{ marginTop: '-24px' }}>
      {/* 1. Global Controls */}
      <div className="glass animate-in" style={{ padding: '24px', gridColumn: 'span 1' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '24px' }}>
          <Globe color="var(--primary-blue)" />
          <h3 className="stat-label">Global Controls</h3>
        </div>
        
        <div style={{ marginBottom: '16px' }}>
          <label className="stat-label">Spawn Multiplier ({spawnMod}x)</label>
          <input 
            type="range" min="0" max="5" step="0.1" value={spawnMod} 
            onChange={(e) => setSpawnMod(e.target.value)}
            style={{ width: '100%', margin: '10px 0' }}
          />
          <button className="premium-btn btn-primary" onClick={() => handlePost('/api/gm/spawn_modifier', { spawn_modifier: spawnMod }, "Spawn modifier updated!")}>Save Mod</button>
        </div>

        <div style={{ marginBottom: '16px' }}>
          <button className="premium-btn btn-warning" style={{ width: '100%' }} onClick={() => handlePost('/api/gm/frenzy', {}, "Frenzy started! Rates 5.0x for 1 hour.")}>
            <Zap size={18}/> Trigger Frenzy Event (1hr)
          </button>
        </div>

        <div>
          <label className="stat-label">Global Announcement</label>
          <textarea 
            className="glass" 
            style={{ width: '100%', height: '60px', marginTop: '8px', color: 'white', padding: '8px' }}
            value={announceMsg} onChange={(e) => setAnnounceMsg(e.target.value)}
          />
          <button className="premium-btn btn-success" style={{ marginTop: '8px' }} onClick={() => handlePost('/api/gm/announce', { message: announceMsg }, "Announcement sent!")}>Broadcast</button>
        </div>
      </div>

      {/* 2. Player Management */}
      <div className="glass animate-in" style={{ padding: '24px', gridColumn: 'span 1' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '24px' }}>
          <ShieldAlert color="var(--danger)" />
          <h3 className="stat-label">Player Management</h3>
        </div>

        <div style={{ marginBottom: '16px', display: 'flex', gap: '8px' }}>
          <input className="glass" placeholder="User ID" style={{ width: '50%', padding: '8px', color: 'white' }} value={giveDustId} onChange={e=>setGiveDustId(e.target.value)} />
          <input className="glass" type="number" placeholder="Amt" style={{ width: '30%', padding: '8px', color: 'white' }} value={giveDustAmt} onChange={e=>setGiveDustAmt(e.target.value)} />
          <button className="premium-btn btn-primary" onClick={() => handlePost('/api/gm/give_dust', { user_id: giveDustId, amount: giveDustAmt }, "Dust granted!")}>Gift</button>
        </div>

        <div style={{ marginBottom: '16px', display: 'flex', gap: '8px' }}>
          <input className="glass" placeholder="User ID" style={{ width: '40%', padding: '8px', color: 'white' }} value={grantBallId} onChange={e=>setGrantBallId(e.target.value)} />
          <select className="glass" style={{ width: '40%', padding: '8px', color: 'white' }} value={grantBallName} onChange={e=>setGrantBallName(e.target.value)}>
            <option value="">Ball...</option>
            {balls.map(b => <option key={b.name} value={b.name}>{b.name}</option>)}
          </select>
          <button className="premium-btn btn-success" onClick={() => handlePost('/api/gm/grant_ball', { user_id: grantBallId, ball_name: grantBallName }, "Ball granted!")}>Grant</button>
        </div>

        <div style={{ display: 'flex', gap: '8px' }}>
          <input className="glass" placeholder="User ID to Ban/Unban" style={{ flex: 1, padding: '8px', color: 'white' }} value={banUserId} onChange={e=>setBanUserId(e.target.value)} />
          <button className="premium-btn btn-danger" onClick={() => handlePost('/api/gm/ban_user', { user_id: banUserId, ban: true }, "User banned!")}>
            <Ban size={18}/> Ban
          </button>
          <button className="premium-btn btn-warning" onClick={() => handlePost('/api/gm/ban_user', { user_id: banUserId, ban: false }, "User unbanned!")}>
             Unban
          </button>
        </div>
      </div>

      {/* 3. Catalogue & Spawning */}
      <div className="glass animate-in" style={{ padding: '24px', gridColumn: 'span 1' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '24px' }}>
          <Dna color="var(--success)" />
          <h3 className="stat-label">Catalogue & Spawning</h3>
        </div>

        <div style={{ marginBottom: '16px', display: 'flex', gap: '8px' }}>
          <input className="glass" placeholder="New Ball Name" style={{ width: '50%', padding: '8px', color: 'white' }} value={newBallName} onChange={e=>setNewBallName(e.target.value)} />
          <input className="glass" type="number" placeholder="Rarity" style={{ width: '25%', padding: '8px', color: 'white' }} value={newBallRarity} onChange={e=>setNewBallRarity(e.target.value)} />
          <button className="premium-btn btn-primary" onClick={() => handlePost('/api/gm/create_ball', { name: newBallName, rarity: newBallRarity, catch_chance: 1.0 }, "Ball added!")}>Add</button>
        </div>

        <div style={{ marginBottom: '16px' }}>
           <h4 className="stat-label" style={{marginBottom: '8px'}}>Force Manual Spawn</h4>
           <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
             <select className="glass" style={{ width: '48%', padding: '8px', color: 'white' }} value={forceGuild} onChange={e=>{setForceGuild(e.target.value); setForceChannel('');}}>
               <option value="">Server...</option>
               {guilds.map(g => <option key={g.id} value={g.id}>{g.name}</option>)}
             </select>
             <select className="glass" style={{ width: '48%', padding: '8px', color: 'white' }} value={forceChannel} onChange={e=>setForceChannel(e.target.value)}>
               <option value="">Channel...</option>
               {(guilds.find(g=>g.id===forceGuild)?.channels||[]).map(c => <option key={c.id} value={c.id}>#{c.name}</option>)}
             </select>
             <select className="glass" style={{ width: '48%', padding: '8px', color: 'white' }} value={forceBall} onChange={e=>setForceBall(e.target.value)}>
               <option value="">Ball...</option>
               {balls.map(b => <option key={b.name} value={b.name}>{b.name}</option>)}
             </select>
             <button className="premium-btn btn-warning" style={{ width: '48%' }} onClick={() => handlePost('/api/gm/force_spawn', { channel_id: forceChannel, ball_name: forceBall }, "Spawn forced!")}>Spawn</button>
           </div>
        </div>

      </div>
    </div>
  );
}
