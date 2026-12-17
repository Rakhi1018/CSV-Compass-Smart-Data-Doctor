import { useState } from 'react';
import { UploadCloud, FileSpreadsheet, Sparkles, ShieldCheck, Download, RefreshCw, CheckCircle2, AlertTriangle, Trash2 } from 'lucide-react';

const API = 'https://csv-compass-smart-data-doctor.onrender.com';
function TablePreview({ rows }) {
  if (!rows?.length) return <div className="empty">No preview available.</div>;
  const cols = Object.keys(rows[0]);
  return <div className="table-wrap"><table><thead><tr>{cols.map(c => <th key={c}>{c}</th>)}</tr></thead><tbody>{rows.map((r,i)=><tr key={i}>{cols.map(c=><td key={c}>{r[c] == null || r[c] === '' ? <span className="null">empty</span> : String(r[c])}</td>)}</tr>)}</tbody></table></div>;
}
export default function App() {
  const [dataset, setDataset] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [removeDuplicates, setRemoveDuplicates] = useState(true);

  async function upload(file) {
    if (!file) return;
    setBusy(true); setError(''); setResult(null);
    const body = new FormData(); body.append('file', file);
    try {
      const res = await fetch(`${API}/api/upload`, { method: 'POST', body });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Upload failed');
      setDataset(data);
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  async function clean() {
    if (!dataset) return;
    setBusy(true); setError('');
    try {
      const res = await fetch(`${API}/api/clean/${dataset.id}?remove_duplicates=${removeDuplicates}`, { method: 'POST' });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Cleaning failed');
      setResult(data);
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  function reset() { setDataset(null); setResult(null); setError(''); }
  const score = result ? result.score_after : dataset?.score;
  return <div className="app">
    <header className="topbar"><div className="brand"><div className="logo"><FileSpreadsheet size={22}/></div><div><strong>CSV Compass</strong><span>SMART DATA DOCTOR</span></div></div><div className="secure"><ShieldCheck size={16}/> Original file stays unchanged</div></header>
    <main>
      <section className="hero"><div className="eyebrow"><Sparkles size={15}/> YOUR DATA, HEALTHIER</div><h1>Messy CSV? <em>We’ll fix it.</em></h1><p>Upload your spreadsheet, find hidden data issues, clean it in one click, and see exactly what changed.</p></section>
      {!dataset ? <section className="upload-card">
        <label className="dropzone" htmlFor="file"><UploadCloud size={42}/><h2>Drop your CSV here</h2><p>or click to browse your computer</p><span className="filetype">CSV files only · Up to 25 MB</span></label>
        <input id="file" type="file" accept=".csv,text/csv" onChange={e=>upload(e.target.files?.[0])}/>
        {busy && <div className="loading"><RefreshCw className="spin"/> Analyzing your dataset…</div>}
      </section> : <section className="workspace">
        <div className="filebar"><div className="fileicon"><FileSpreadsheet/></div><div><strong>{dataset.filename}</strong><span>{dataset.rows.toLocaleString()} rows · {dataset.columns} columns</span></div><button className="ghost" onClick={reset}><Trash2 size={16}/> Start over</button></div>
        <div className="summary-grid">
          <div className="score-card"><span>DATA QUALITY SCORE</span><div className="score">{score}<small>/100</small></div><div className="scoreline"><div style={{width:`${score}%`}}/></div><p>{result ? `Improved by ${result.score_after-result.score_before} points` : 'Initial dataset health'}</p></div>
          <div className="stat-card"><span>ISSUES FOUND</span><strong>{dataset.issues.length}</strong><p>{result ? `${result.issues_after.length} still need attention` : 'Potential data quality problems'}</p></div>
          <div className="stat-card"><span>MISSING CELLS</span><strong>{result ? result.remaining_missing : dataset.issues.find(x=>x.type==='Missing values')?.count || 0}</strong><p>{result ? 'Remaining after cleaning' : 'Empty values detected'}</p></div>
        </div>
        {!result ? <div className="report-card"><div className="section-title"><div><h2>Data Doctor Report</h2><p>We checked your file. Here’s what we found.</p></div><span className="tag">{dataset.issues.length} issue types</span></div>
          {dataset.issues.length ? <div className="issues">{dataset.issues.map((issue,i)=><div className="issue" key={i}><AlertTriangle size={18}/><div><strong>{issue.type} <span className="count">{issue.count}</span></strong><p>{issue.description}</p></div></div>)}</div> : <div className="good"><CheckCircle2/> No common data quality issues detected.</div>}
          <div className="clean-action"><label className="toggle"><input type="checkbox" checked={removeDuplicates} onChange={e=>setRemoveDuplicates(e.target.checked)}/> Remove exact duplicate rows</label><button className="primary" onClick={clean} disabled={busy}><Sparkles size={18}/>{busy ? 'Cleaning…' : 'Clean my data'}</button></div>
        </div> : <div className="report-card"><div className="section-title"><div><h2><CheckCircle2 className="green"/> Cleaning completed</h2><p>Here’s the change log. Your original upload was not modified.</p></div><button className="primary" onClick={()=>window.location.href=`${API}${result.download_url}`}><Download size={18}/> Download cleaned CSV</button></div>
          <div className="metrics"><div><span>Rows</span><strong>{result.rows_before} → {result.rows_after}</strong></div><div><span>Columns</span><strong>{result.columns_before} → {result.columns_after}</strong></div><div><span>Quality score</span><strong>{result.score_before} → {result.score_after}</strong></div></div>
          <h3 className="subhead">What CSV Compass changed</h3><div className="change-log">{result.changes.map((c,i)=><div key={i}><CheckCircle2 size={17}/>{c}</div>)}</div>
          {result.issues_after.length>0 && <div className="remaining"><AlertTriangle size={18}/><div><strong>Items to review manually</strong><p>{result.issues_after.map(x=>`${x.type} (${x.count})`).join(' · ')}</p></div></div>}
        </div>}
        <div className="preview-card"><div className="section-title"><div><h2>{result ? 'Cleaned data preview' : 'Original data preview'}</h2><p>First 12 rows · Review before downloading</p></div><span className="tag">LIVE PREVIEW</span></div><TablePreview rows={result ? result.preview : dataset.preview}/></div>
      </section>}
      {error && <div className="error">{error}</div>}
      <footer><span>CSV Compass · Smart Data Doctor</span><span>Clean safely. Understand every change.</span></footer>
    </main>
  </div>;
}
