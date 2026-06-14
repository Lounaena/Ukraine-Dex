import React, { useState, useEffect } from 'react';
import { Package, Plus, Edit2, Trash2, X, Save, ImagePlus } from 'lucide-react';

export default function CataloguePanel() {
  const [balls, setBalls] = useState([]);
  const [newBallName, setNewBallName] = useState('');
  const [newBallRarity, setNewBallRarity] = useState(10);
  const [newBallChance, setNewBallChance] = useState(1.0);
  
  const [editingBall, setEditingBall] = useState(null);
  const [uploadTarget, setUploadTarget] = useState(null);

  const fetchBalls = async () => {
    try {
      const res = await fetch('/api/gm/balls');
      const data = await res.json();
      setBalls(data);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    fetchBalls();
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
        fetchBalls();
        setEditingBall(null);
      } else {
        alert("Error: " + data.error);
      }
    } catch (e) {
      alert("Network Error: " + e.message);
    }
  };

  const handleAdd = () => {
    if(!newBallName) return;
    handlePost('/api/gm/create_ball', { name: newBallName, rarity: newBallRarity, catch_chance: newBallChance }, "Ball added!");
    setNewBallName('');
  };

  const handleDelete = (name) => {
    if(window.confirm(`Are you SURE you want to delete ${name}? This will perform a Deep Cleanup (removing art, trades, recipes, and compensating owners).`)) {
      handlePost('/api/gm/delete_ball', { name }, `${name} permanently deleted!`);
    }
  };

  const startEdit = (ball) => {
    setEditingBall({
      old_name: ball.name,
      new_name: ball.name,
      new_rarity: ball.rarity,
      new_catch_chance: ball.catch_chance
    });
  };

  const saveEdit = () => {
    handlePost('/api/gm/edit_ball', editingBall, "Ball updated!");
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (!file || !uploadTarget) return;

    const reader = new FileReader();
    reader.onload = async (event) => {
      const base64Data = event.target.result;
      handlePost('/api/gm/upload_art', { ball_name: uploadTarget, image_data: base64Data }, `Art uploaded for ${uploadTarget}!`);
      setUploadTarget(null);
      e.target.value = ''; // Reset input
    };
    reader.readAsDataURL(file);
  };

  return (
    <div className="animate-in" style={{ padding: '24px' }}>
      <input 
        type="file" 
        id="art-upload" 
        accept="image/png" 
        style={{ display: 'none' }} 
        onChange={handleFileChange}
      />
      <div className="glass" style={{ padding: '24px', marginBottom: '24px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '16px' }}>
          <Plus color="var(--success)" />
          <h3 className="stat-label">Create New Ball</h3>
        </div>
        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
          <input className="glass" placeholder="Ball Name" style={{ flex: 2, padding: '12px', color: 'white' }} value={newBallName} onChange={e=>setNewBallName(e.target.value)} />
          <input className="glass" type="number" placeholder="Rarity (e.g. 10)" style={{ flex: 1, padding: '12px', color: 'white' }} value={newBallRarity} onChange={e=>setNewBallRarity(e.target.value)} />
          <input className="glass" type="number" step="0.1" placeholder="Catch Chance (e.g. 1.0)" style={{ flex: 1, padding: '12px', color: 'white' }} value={newBallChance} onChange={e=>setNewBallChance(e.target.value)} />
          <button className="premium-btn btn-success" onClick={handleAdd}>Create</button>
        </div>
      </div>

      <div className="glass" style={{ padding: '24px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '24px' }}>
          <Package color="var(--primary-blue)" />
          <h3 className="stat-label">Ball Catalogue ({balls.length})</h3>
        </div>
        
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', textAlign: 'left', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid rgba(255,255,255,0.1)' }}>
                <th style={{ padding: '12px', color: 'var(--text-dim)' }}>Name</th>
                <th style={{ padding: '12px', color: 'var(--text-dim)' }}>Rarity</th>
                <th style={{ padding: '12px', color: 'var(--text-dim)' }}>Catch Chance</th>
                <th style={{ padding: '12px', color: 'var(--text-dim)', textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {balls.map(b => (
                <tr key={b.name} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
                  {editingBall?.old_name === b.name ? (
                    <>
                      <td style={{ padding: '8px' }}><input className="glass" style={{color:'white', padding:'4px'}} value={editingBall.new_name} onChange={e=>setEditingBall({...editingBall, new_name: e.target.value})} /></td>
                      <td style={{ padding: '8px' }}><input className="glass" type="number" style={{width:'80px', color:'white', padding:'4px'}} value={editingBall.new_rarity} onChange={e=>setEditingBall({...editingBall, new_rarity: e.target.value})} /></td>
                      <td style={{ padding: '8px' }}><input className="glass" type="number" step="0.1" style={{width:'80px', color:'white', padding:'4px'}} value={editingBall.new_catch_chance} onChange={e=>setEditingBall({...editingBall, new_catch_chance: e.target.value})} /></td>
                      <td style={{ padding: '8px', textAlign: 'right' }}>
                        <button className="premium-btn btn-success" style={{padding:'6px 12px', marginRight:'8px'}} onClick={saveEdit}><Save size={14}/></button>
                        <button className="premium-btn btn-danger" style={{padding:'6px 12px'}} onClick={()=>setEditingBall(null)}><X size={14}/></button>
                      </td>
                    </>
                  ) : (
                    <>
                      <td style={{ padding: '12px' }}>{b.name}</td>
                      <td style={{ padding: '12px' }}>{b.rarity}</td>
                      <td style={{ padding: '12px' }}>{b.catch_chance}</td>
                      <td style={{ padding: '12px', textAlign: 'right' }}>
                        {b.needs_art && (
                          <button 
                            className="premium-btn glass" 
                            style={{padding:'6px 12px', marginRight:'8px'}} 
                            onClick={() => {
                              setUploadTarget(b.name);
                              document.getElementById('art-upload').click();
                            }}
                            title="Upload Art"
                          >
                            <ImagePlus size={14} color="var(--primary-yellow)"/>
                          </button>
                        )}
                        <button className="premium-btn btn-primary" style={{padding:'6px 12px', marginRight:'8px'}} onClick={() => startEdit(b)}><Edit2 size={14}/></button>
                        <button className="premium-btn btn-danger" style={{padding:'6px 12px'}} onClick={() => handleDelete(b.name)}><Trash2 size={14}/></button>
                      </td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
