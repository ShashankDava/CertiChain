import React,{useEffect,useRef,useState} from 'react';
import {useSearchParams} from 'react-router-dom';
import {AlertTriangle,ArrowRight,FileSearch,Hash,ScanLine,ShieldCheck,UploadCloud} from 'lucide-react';
import {Html5Qrcode} from 'html5-qrcode';
import {api,dateText,errorText} from './api';

const idPattern=/^0x[0-9a-f]{64}$/i;
const methods=[[FileSearch,'pdf','Upload PDF'],[Hash,'id','Certificate ID'],[ScanLine,'qr','Scan QR code']];
export function Verify(){
  const [params]=useSearchParams();
  const incoming=params.get('id')||'';
  const [mode,setMode]=useState(incoming?'id':'pdf');
  const [id,setId]=useState(incoming);
  const [file,setFile]=useState(null);
  const [busy,setBusy]=useState(false);
  const [camera,setCamera]=useState(false);
  const [error,setError]=useState('');
  const [result,setResult]=useState(null);
  const scanner=useRef(null);

  async function check(method,identifier,document){
    setBusy(true);setError('');setResult(null);
    try{
      let body={id:identifier.trim(),method};
      if(method==='pdf'){
        body=new FormData();body.append('file',document);
        if(identifier.trim()) body.append('id',identifier.trim());
      }
      const {data}=await api.post('/verify',body);
      setResult(data);
    }catch(err){
      if(err.response?.data?.status==='unavailable') setResult(err.response.data);
      else setError(errorText(err));
    }finally{setBusy(false);}
  }

  useEffect(()=>{
    if(idPattern.test(incoming)){
      setMode('id');setId(incoming);check('qr',incoming);
    }
  },[incoming]);

  function qrResult(text){
    let identifier=text.trim();
    if(!idPattern.test(identifier)){
      try{identifier=new URL(identifier).searchParams.get('id')||'';}catch{identifier='';}
    }
    if(!idPattern.test(identifier)){setError('This QR code does not contain a CertiChain certificate ID.');return;}
    setCamera(false);setId(identifier);check('qr',identifier);
  }

  useEffect(()=>{
    if(!camera) return;
    let active=true;
    let scanned=false;
    const reader=new Html5Qrcode('qr-camera');
    scanner.current=reader;
    const started=reader.start({facingMode:'environment'},{fps:8,qrbox:220},text=>{
      if(active&&!scanned){scanned=true;qrResult(text);setCamera(false);}
    }).catch(()=>{if(active){setError('Camera access is unavailable. Try uploading a QR image.');setCamera(false);}});
    return ()=>{active=false;scanner.current=null;void started.then(async()=>{if(reader.isScanning) await reader.stop();reader.clear();}).catch(()=>{});};
  },[camera]);

  async function image(event){
    const selected=event.target.files[0];
    if(!selected) return;
    setError('');setResult(null);setBusy(true);
    let reader;
    try{
      if(selected.size>8*1024*1024) throw new Error('Image exceeds 8 MB');
      reader=new Html5Qrcode('qr-file-reader');
      qrResult(await reader.scanFile(selected,false));
    }catch(err){setError(err.message||'No readable QR code was found in that image.');}
    finally{reader?.clear();event.target.value='';setBusy(false);}
  }
  const good=['active','record_active'].includes(result?.status);
  return <main className="wrap page verify-page">
    <div className="section-head"><span className="tile-icon"><ShieldCheck size={24}/></span><h1>Verify a certificate</h1><p>Check an academic credential against the Ethereum registry.</p></div>
    <section className="card verify-card">
      <div className="tabs" aria-label="Verification method">{methods.map(([Icon,key,label])=><button key={key} type="button" disabled={busy} className={mode===key?'active':''} onClick={()=>{setMode(key);setCamera(false);setError('');setResult(null);}}><Icon size={18}/>{label}</button>)}</div>
      {mode!=='qr'?<form className="form verify-form" onSubmit={e=>{e.preventDefault();check(mode,id,file);}}>
        {mode==='pdf'&&<><p>Compare the PDF’s SHA-256 hash with the hash recorded on Ethereum.</p><label className="drop"><UploadCloud size={29}/><strong>{file?file.name:'Choose a certificate PDF'}</strong><small>PDF up to 8 MB</small><input type="file" accept=".pdf,application/pdf" onChange={e=>setFile(e.target.files[0]||null)} required/></label></>}
        {mode==='id'&&<p>Look up issuer and revocation status. Upload the PDF to check document integrity.</p>}
        <label>Certificate ID {mode==='pdf'&&<small>(optional)</small>}<input value={id} onChange={e=>setId(e.target.value)} placeholder="0x…" maxLength={66} required={mode==='id'}/></label>
        <button className="button primary" disabled={busy}>{busy?'Checking registry…':'Verify certificate'} <ArrowRight size={18}/></button>
      </form>:<div className="form verify-form"><p>Scan a code to look up its blockchain record. Upload the PDF to check document integrity.</p>
        {!camera&&<button className="button primary" disabled={busy} onClick={()=>{setError('');setResult(null);setCamera(true);}}>Open camera <ScanLine size={18}/></button>}
        {camera&&<><div id="qr-camera"/><button className="button outline" onClick={()=>setCamera(false)}>Close camera</button></>}
        {!camera&&<label>Upload a QR image<input type="file" accept="image/*" onChange={image} disabled={busy}/></label>}
        <div id="qr-file-reader" hidden/>
      </div>}
      {error&&<p className="notice error result-margin" role="alert">{error}</p>}
    </section>
    {result&&<section className={'card verify-result '+(good?'good':'warn')} aria-live="polite">
      <div className="result-heading">{good?<ShieldCheck/>:<AlertTriangle/>}<div><h2>{result.label}</h2><p>{result.method==='pdf'?'PDF integrity verification':'Blockchain record lookup'}</p></div></div>
      {result.status==='missing'&&result.method==='pdf'&&<p>If PDF metadata was removed, enter its certificate ID and retry.</p>}
      <dl>{[['Institution',result.institution],['Certificate ID',result.id],['Issue date',result.date&&dateText(result.date)],['Issuance transaction',result.tx],['Verified at',new Date(result.verifiedAt).toLocaleString()]].filter(([,v])=>v).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    </section>}
  </main>;
}