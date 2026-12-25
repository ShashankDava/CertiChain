import React,{useEffect,useState} from 'react';
import {Link} from 'react-router-dom';
import {ArrowRight,ArrowUpRight,Blocks,Check,ChevronDown,FileCheck2,FileSearch,Fingerprint,Globe2,GraduationCap,Landmark,Link2,ScanLine,ShieldCheck} from 'lucide-react';
import {api} from './api';
import {Brand} from './main';
const features=[
  [Fingerprint,'Tamper-evident by design','A SHA-256 fingerprint detects changes to any byte of the original PDF.'],
  [Landmark,'Authorized institutions','Verified institution wallets sign every credential issued to the registry.'],
  [ScanLine,'Three ways to verify','Upload the original PDF, enter a certificate ID, or scan its QR code.'],
  [Globe2,'Privacy built in','Public results show credential status and issuer details while keeping student data private.']
];
const steps=[
  [GraduationCap,'The institution issues','An approved institution creates a digital certificate and signs its issuance with MetaMask.'],
  [Link2,'Ethereum anchors the proof','The PDF fingerprint and an opaque ID are recorded on the certificate registry.'],
  [FileSearch,'Anyone can verify','A recruiter can look up the record or upload a PDF to check its integrity.']
];
const questions=[
  ['Do I need an account to verify a certificate?','No. Anyone can check a certificate ID, scan a QR code, or upload a PDF from the verification page.'],
  ['What is the difference between PDF and QR verification?','A QR code or ID checks the status of the blockchain record. Uploading the original PDF also checks every document byte against its recorded SHA-256 hash.'],
  ['What happens if a certificate is revoked?','The registry permanently marks it revoked. Later checks report the revocation even if an original signed document is presented.'],
  ['What information is stored on Ethereum?','Only the opaque identifier, SHA-256 digest, issuer wallet, issuance timestamp, and revocation state are recorded for each certificate.']
];
export function Landing(){
  const [stats,setStats]=useState(null);
  useEffect(()=>{api.get('/stats').then(r=>setStats(r.data)).catch(()=>{});},[]);
  return <main>
    <section className="hero"><div className="wrap hero-grid">
      <div className="hero-copy">
        <div className="pill"><span/> BLOCKCHAIN CREDENTIAL REGISTRY</div>
        <h1>Credentials you<br className="desktop"/> can <em>trust.</em></h1>
        <p>Issue, share, and verify academic certificates with proof anchored on Ethereum. Instant verification for institutions, students, and employers.</p>
        <div className="hero-actions"><Link className="button primary large" to="/verify"><ShieldCheck size={20}/> Verify a certificate <ArrowRight size={18}/></Link><Link className="button outline large" to="/register">For institutions <ArrowUpRight size={17}/></Link></div>
        <div className="trust"><span><Check size={16}/> No account to verify</span><span><Check size={16}/> Student data stays private</span></div>
      </div>
      <div className="hero-visual" aria-label="Illustration of a digital certificate and Ethereum verification">
        <div className="visual-caption"><span className="visual-dot"/> DIGITAL CREDENTIAL</div>
        <div className="visual-grid"/>
        <div className="paper">
          <div className="paper-frame"/>
          <div className="paper-symbol"><GraduationCap size={25}/></div>
          <small>NORTHSTAR INSTITUTE</small><strong>Certificate of Achievement</strong>
          <div className="paper-line"/><div className="paper-line short"/>
          <div className="paper-foot"><div/><span><ShieldCheck size={23}/></span><div/></div>
        </div>
        <div className="visual-result"><div className="result-icon"><ShieldCheck size={25}/></div><div><b>Credential verified</b><small>Proof anchored on Ethereum</small></div><Check size={18}/></div>
        <div className="visual-index"><Blocks size={15}/> ETHEREUM REGISTRY</div>
        <span className="visual-demo">ILLUSTRATION</span>
      </div>
    </div></section>
    <section className="stats-band"><div className="wrap stats-grid">
      {[[FileCheck2,'certificates','Certificates issued'],[Landmark,'institutions','Authorized institutions'],[ShieldCheck,'verifications','Verification requests']].map(([Icon,key,label])=><div className="stat" key={key}><span className="tile-icon"><Icon size={22}/></span><div><b>{stats?.[key]?.toLocaleString()??'—'}</b><small>{label}</small></div></div>)}
      <span className="live"><i/> {stats?'Live registry data':'Registry data unavailable'}</span>
    </div></section>
    <section className="wrap section" id="how"><div className="section-head"><span>THE PROCESS</span><h2>How CertiChain works</h2><p>From the institution’s signature to an employer’s verification.</p></div><div className="cards three">{steps.map(([Icon,title,body])=><article className="card" key={title}><span className="tile-icon"><Icon size={23}/></span><h3>{title}</h3><p>{body}</p></article>)}</div></section>
    <section className="feature-band" id="features"><div className="wrap section"><div className="section-head"><span>THE PLATFORM</span><h2>Built for verifiable credentials</h2></div><div className="cards four">{features.map(([Icon,title,body])=><article className="card" key={title}><span className="tile-icon"><Icon size={22}/></span><h3>{title}</h3><p>{body}</p></article>)}</div></div></section>
    <section className="wrap section faq"><div className="section-head"><span>COMMON QUESTIONS</span><h2>Frequently asked questions</h2></div>{questions.map(([question,answer])=><details key={question}><summary>{question}<ChevronDown size={18}/></summary><p>{answer}</p></details>)}</section>
    <footer><div className="wrap footer"><Brand/><p>Digital certificate issuance and verification.</p><Link to="/verify">Verify a certificate <ArrowUpRight size={15}/></Link></div></footer>
  </main>;
}
