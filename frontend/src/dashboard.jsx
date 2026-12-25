import React,{useEffect,useState} from 'react';
import {Link,NavLink,Route,Routes} from 'react-router-dom';
import {Activity,ArrowUpRight,ClipboardList,Download,FileBadge,FilePlus,Landmark,LayoutDashboard,LogOut,QrCode,Search,ShieldCheck,Users,Wallet} from 'lucide-react';
import {Bar,BarChart,CartesianGrid,ResponsiveContainer,Tooltip,XAxis,YAxis} from 'recharts';
import {api,compact,dateText,errorText,registryContract,wallet} from './api';
import {useApp} from './main';

const roleNames={super:'Super administrator',college:'Institution administrator',student:'Student',hr:'Employer / recruiter'};
function useResource(path, revision=0){
  const [state,setState]=useState({data:null,error:''});
  useEffect(()=>{
    const controller=new AbortController();
    api.get(path,{signal:controller.signal}).then(response=>setState({data:response.data,error:''})).catch(error=>{
      if(!controller.signal.aborted)setState({data:null,error:errorText(error)});
    });
    return ()=>controller.abort();
  },[path,revision]);
  return state;
}
function State({state,children}){
  if(state.error)return <p className="notice error">{state.error}</p>;
  if(!state.data)return <p className="loading">Loading…</p>;
  return children(state.data);
}
function Form({schema,onSubmit,label,initial={},busy}){
  return <form className="form grid-form" onSubmit={event=>{event.preventDefault();onSubmit(Object.fromEntries(new FormData(event.currentTarget)),event.currentTarget);}}>
    {schema.map(([name,title,type='text',options])=><label key={name}>{title}
      {options?<select name={name} defaultValue={initial[name]||''} required><option value="" disabled>Select a student</option>{options.map(item=><option key={item.id} value={item.roll}>{item.name} · {item.roll}</option>)}</select>
      :<input name={name} type={type} defaultValue={initial[name]} required minLength={type==='password'?12:undefined} maxLength={type==='password'?128:160} {...(name==='cgpa'?{min:0,max:10,step:0.01}:name==='year'?{min:1900,max:2200}: {})}/>}</label>)}
    <button className="button primary" disabled={busy}>{busy?'Working…':label}</button>
  </form>;
}
function Table({heads,rows,empty='No records yet.'}){
  return rows.length?<div className="table-scroll"><table><thead><tr>{heads.map(head=><th key={head}>{head}</th>)}</tr></thead><tbody>{rows.map(([key,...cells])=><tr key={key}>{cells.map((cell,index)=><td key={index}>{cell}</td>)}</tr>)}</tbody></table></div>:<p className="empty">{empty}</p>;
}
function Badge({value}){return <span className={'badge '+value}>{value.replaceAll('_',' ')}</span>;}
function Panel({title,children}){return <section className="card panel"><h2>{title}</h2>{children}</section>;}
function useAction(){
  const {notify}=useApp();
  const [busy,setBusy]=useState(false);
  const [revision,reload]=useState(0);
  async function run(action,label){
    setBusy(true);
    try{await action();notify(label);}
    catch(err){notify(errorText(err),'error');}
    finally{setBusy(false);reload(count=>count+1);}
  }
  return {busy,revision,run};
}
function Overview(){
  const {user}=useApp();
  const state=useResource('/analytics');
  if(user.role==='hr')return <Panel title="Verify job applicant credentials"><p>Look up a certificate by ID or QR code, or compare its original PDF with the blockchain record.</p><Link className="button primary" to="/verify">Open verification <ArrowUpRight size={17}/></Link></Panel>;
  return <State state={state}>{data=>{
    const checks=Object.entries(data.verification).map(([status,count])=>({status:status.replace('record_active','lookup'),count}));
    const metrics=user.role==='student'?[['My certificates',data.issued],['Revoked',data.revoked]]:[
      ['Certificates issued',data.issued],['Registered students',data.students],...(user.role==='super'?[['Authorized colleges',data.institutions]]:[]),
      ['Verification requests',checks.reduce((count,row)=>count+row.count,0)],['Modified documents',data.verification.mismatch||0],['Revoked',data.revoked]];
    return <div className="stack"><div className="metrics">{metrics.map(([name,value])=><div className="card metric" key={name}><small>{name}</small><b>{value}</b></div>)}</div>
      <div className="cards two">{[[data.monthly,'Monthly certificate issuance','month','issued'],...(user.role==='student'?[]:[[checks,'Verification results','status','count']])].map(([rows,title,x,y])=><Panel key={title} title={title}>{rows.length?<ResponsiveContainer width="100%" height={230}><BarChart data={rows}><CartesianGrid vertical={false} stroke="var(--line)"/><XAxis dataKey={x} tick={{fill:'var(--muted)',fontSize:12}}/><YAxis allowDecimals={false} tick={{fill:'var(--muted)',fontSize:12}}/><Tooltip contentStyle={{background:'var(--surface)',borderColor:'var(--line)'}}/><Bar dataKey={y} fill="var(--accent)" radius={[5,5,0,0]}/></BarChart></ResponsiveContainer>:<p className="empty">Activity will appear here as records are added.</p>}</Panel>)}</div>
      {user.role!=='student'&&<Panel title="Recent blockchain transactions"><Table heads={['Transaction','Action','Date']} rows={data.transactions.map(t=>[t.hash,<code title={t.hash}>{compact(t.hash)}</code>,t.action,dateText(t.date)])}/></Panel>}
    </div>;
  }}</State>;
}
function WalletPanel(){
  const {user,setUser}=useApp();
  const {busy,run}=useAction();
  return <Panel title="Institution wallet">
    <p><Badge value={user.status||'pending'}/> {user.institution}</p>
    {user.wallet&&<p><code>{user.wallet}</code></p>}
    {!user.wallet&&['pending','rejected'].includes(user.status)&&<button disabled={busy} className="button primary" onClick={()=>run(async()=>{
      const signer=await wallet();
      const {data}=await api.post('/wallet/challenge',{wallet:await signer.getAddress()});
      const signature=await signer.signMessage(data.message);
      const updated=await api.post('/wallet/confirm',{signature});
      setUser({...user,wallet:updated.data.wallet});
    },'Wallet ownership verified')}><Wallet size={18}/> {busy?'Waiting for MetaMask…':'Connect and prove ownership'}</button>}
    <p className="muted">Institutions need platform approval and an authorized wallet before issuing credentials.</p>
  </Panel>;
}
function Institutions(){
  const {busy,revision,run}=useAction();
  const state=useResource('/institutions',revision);
  const [recover,setRecover]=useState(null);
  async function action(item,kind){
    if(!window.confirm(kind==='suspend'?'Suspend this institution? Existing certificates will show Unrecognized Issuer.':kind==='reject'?'Reject this application?':'Authorize this institution’s wallet?'))return;
    await run(async()=>{
      if(kind==='reject'){await api.post('/institutions/'+item.id,{action:kind});return;}
      const contract=await registryContract();
      const tx=await contract[kind==='authorize'?'authorizeIssuer':'removeIssuer'](item.wallet);
      setRecover({id:item.id,action:kind,tx:tx.hash});
      await tx.wait();
      await api.post('/institutions/'+item.id,{action:kind,tx:tx.hash});
      setRecover(null);
    },'Institution updated');
  }
  return <div className="stack"><Panel title="Institution applications"><State state={state}>{items=><Table heads={['ID','Institution','University','Wallet','Status','Actions']} rows={items.map(item=>[item.id,item.id,item.name,item.university,<code title={item.wallet}>{compact(item.wallet)}</code>,<Badge value={item.status}/>,
    <div className="row-actions">{item.wallet&&<button className="button outline small" disabled={busy} onClick={()=>action(item,item.status==='active'?'suspend':'authorize')}>{item.status==='active'?'Suspend':'Authorize'}</button>}{item.status==='pending'&&<button className="button outline small" disabled={busy} onClick={()=>action(item,'reject')}>Reject</button>}</div>])}/>}</State></Panel>
    <Panel title="Reconcile a wallet transaction"><Form key={recover?.tx||'recover'} schema={[[ 'id','Institution number','number'],['action','Action (authorize or suspend)'],['tx','Transaction hash']]} initial={recover||{}} busy={busy} label="Confirm transaction" onSubmit={body=>run(async()=>{await api.post('/institutions/'+body.id,body);setRecover(null);},'Institution updated')}/></Panel>
  </div>;
}
function Students(){
  const {user}=useApp();
  const {busy,revision,run}=useAction();
  const state=useResource('/students',revision);
  const [editing,setEditing]=useState(null);
  const schema=[['name','Full name'],['email','Email','email'],['roll','Roll number']];
  const canEdit=user.role==='college'&&user.status==='active';
  return <div className="stack">{canEdit&&<Panel title={editing?'Edit student':'Register a student'}><Form key={editing?.id||'new'} initial={editing||{}} schema={editing?schema:[...schema,['password','Initial password','password']]} busy={busy} label={editing?'Save changes':'Register student'}
    onSubmit={(body,form)=>run(async()=>{if(editing)await api.patch('/students/'+editing.id,body);else await api.post('/students',body);setEditing(null);form.reset();},editing?'Student updated':'Student registered')}/>
    {editing&&<button className="button outline small" onClick={()=>setEditing(null)}>Cancel edit</button>}</Panel>}
    <Panel title="Student records"><State state={state}>{items=><Table heads={['Name','Roll number','Email',...(canEdit?['Actions']:[])]} rows={items.map(item=>[item.id,item.name,item.roll,item.email,...(canEdit?[<button className="button outline small" onClick={()=>setEditing(item)}>Edit</button>]:[])])}/>}</State></Panel>
  </div>;
}
async function signCertificate(item, mode){
  const contract=await registryContract();
  const tx=mode==='issue'?await contract.issueCertificate(item.id,item.digest):await contract.revokeCertificate(item.id);
  await tx.wait();
  await api.post('/certificates/'+item.id+'/sync');
}
function Issue(){
  const {user}=useApp();
  const {busy,run}=useAction();
  const state=useResource('/students');
  if(user.status!=='active')return <Panel title="Issue certificates"><p>Connect a wallet and wait for approval before issuing.</p><Link className="button outline" to="/dashboard/wallet">Open wallet settings</Link></Panel>;
  return <div className="stack"><Panel title="Individual certificate"><State state={state}>{students=>students.length?<Form schema={[[ 'roll','Student','text',students],['course','Course'],['branch','Branch'],['cgpa','CGPA','number'],['year','Graduation year','number']]} busy={busy} label="Prepare and sign" onSubmit={(body,form)=>run(async()=>{
      const {data}=await api.post('/certificates',body);form.reset();await signCertificate(data,'issue');
    },'Certificate issued')}/>:<p className="empty">Register a student to start issuing certificates.</p>}</State>
    <p className="muted">If signing or confirmation is interrupted, recover the draft from Certificates.</p></Panel>
    <Panel title="Bulk certificate issuance"><p>Upload a CSV or XLSX with columns in this order: roll, course, branch, cgpa, year. MetaMask will prompt for each draft.</p>
      <form className="form" onSubmit={event=>{event.preventDefault();const form=event.currentTarget;const body=new FormData(form);run(async()=>{
        const {data}=await api.post('/certificates/bulk',body);form.reset();
        for(const item of data)await signCertificate(item,'issue');
      },'All certificates issued');}}>
        <label>Spreadsheet<input type="file" name="file" accept=".csv,.xlsx" required/></label><button className="button primary" disabled={busy}>{busy?'Working…':'Prepare and sign batch'}</button>
      </form>
    </Panel></div>;
}
function Certificates(){
  const {user}=useApp();
  const {busy,revision,run}=useAction();
  const state=useResource('/certificates',revision);
  const [search,setSearch]=useState('');
  const [status,setStatus]=useState('');
  const [detail,setDetail]=useState(null);
  const [validity,setValidity]=useState(null);
  const manage=user.role==='college'||user.role==='super';
  const sign=user.role==='college'&&user.status==='active';
  return <div className="stack"><Panel title="Certificate registry"><div className="filters"><label className="search"><Search size={17}/><input aria-label="Search certificates" placeholder="Search ID, student or course" value={search} onChange={event=>setSearch(event.target.value)}/></label>
    <select aria-label="Filter by status" value={status} onChange={event=>setStatus(event.target.value)}><option value="">All statuses</option><option value="issued">Issued</option><option value="pending">Pending</option><option value="revoked">Revoked</option></select></div>
    <State state={state}>{items=><Table heads={['Certificate','Student','Course','Status','Actions']} rows={items.filter(item=>(!status||item.status===status)&&[item.id,item.student,item.course].some(text=>text.toLowerCase().includes(search.toLowerCase()))).map(item=>[item.id,
      <code title={item.id}>{compact(item.id)}</code>,item.student,item.course,<Badge value={item.status}/>,
      <div className="row-actions"><button className="button outline small" onClick={()=>{setDetail(item);setValidity(null);}}>Details</button>
      {item.issueTx&&<a className="button outline small" href={'/api/certificates/'+item.id+'/pdf'}><Download size={15}/> PDF</a>}
      {sign&&item.status==='pending'&&<button disabled={busy} className="button primary small" onClick={()=>run(()=>signCertificate(item,'issue'),'Certificate issued')}>Sign</button>}
      {manage&&<button disabled={busy} className="button outline small" onClick={()=>run(async()=>{await api.post('/certificates/'+item.id+'/sync');setDetail(null);},'Blockchain status synced')}>Sync</button>}
      {(sign||user.role==='super')&&item.status==='issued'&&<button disabled={busy} className="button outline small danger" onClick={()=>{if(window.confirm('Permanently revoke this certificate?'))run(async()=>{await signCertificate(item,'revoke');setDetail(null);},'Certificate revoked');}}>Revoke</button>}</div>])}/>}</State>
    </Panel>
    {detail&&<Panel title="Certificate details"><div className="certificate-detail"><dl>{[['Certificate ID',detail.id],['Institution',detail.institution],['Student',detail.student],['Class',detail.year],['CGPA',detail.cgpa],['Issuer wallet',detail.issuer],['PDF SHA-256',detail.digest],['Issued',dateText(detail.date)],['Issuance transaction',detail.issueTx],['Revocation transaction',detail.revokeTx]].filter(([,value])=>value!=null).map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>{detail.issueTx&&<img width="140" height="140" alt="Certificate verification QR code" src={'/api/certificates/'+detail.id+'/qr'}/>}</div>
      <div className="row-actions">{detail.issueTx&&<><Link className="button outline small" to={'/verify?id='+detail.id}><QrCode size={16}/> Open verification link</Link>
      <button className="button outline small" disabled={busy} onClick={()=>run(()=>navigator.clipboard.writeText(detail.url),'Verification link copied')}>Copy link</button>
      <button className="button outline small" disabled={busy} onClick={()=>run(async()=>{const {data}=await api.post('/verify',{id:detail.id});setValidity(data.label);},'Registry checked')}>Check validity</button></>}
      <button className="button outline small" onClick={()=>setDetail(null)}>Close details</button></div>
      {validity&&<p className="notice">{validity}</p>}</Panel>}
  </div>;
}
function Audit(){
  const state=useResource('/audit');
  return <Panel title="Audit trail"><State state={state}>{items=><Table heads={['Action','Actor ID','Target','Date']} rows={items.map(item=>[item.id,item.action,item.actor??'System',<code title={item.target}>{compact(item.target)}</code>,dateText(item.date)])}/>}</State></Panel>;
}
function Profile(){
  const {user}=useApp();
  return <Panel title="Profile"><dl>{[['Name',user.name],['Email',user.email],['Role',roleNames[user.role]],['Institution',user.institution],['Roll number',user.roll]].filter(([,v])=>v).map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl></Panel>;
}
export function Dashboard(){
  const {user,logout}=useApp();
  const RoleIcon={super:Landmark,college:FilePlus,student:FileBadge,hr:ShieldCheck}[user.role];
  const menus=[
    [LayoutDashboard,'Overview','',Overview],...(user.role==='super'?[[Landmark,'Institutions','institutions',Institutions],[ClipboardList,'Audit logs','audit',Audit]]:[]),
    ...(user.role==='college'?[[Wallet,'Wallet','wallet',WalletPanel],[FilePlus,'Issue certificates','issue',Issue]]:[]),
    ...(['super','college'].includes(user.role)?[[Users,'Students','students',Students]]:[]),
    ...(user.role!=='hr'?[[FileBadge,'Certificates','certificates',Certificates]]:[]),
    [Activity,'Profile','profile',Profile]
  ];
  return <main className="dashboard" data-role={user.role}><aside className="sidebar"><div className="workspace-role"><span className="tile-icon"><RoleIcon size={20}/></span><div><b>Workspace</b><small>{roleNames[user.role]}</small></div></div>
    <nav aria-label="Workspace">{menus.map(([Icon,label,path])=><NavLink key={path} end to={path?'/dashboard/'+path:'/dashboard'}><Icon size={18}/>{label}</NavLink>)}
      <Link to="/verify"><ShieldCheck size={18}/> Verify certificate</Link></nav><button className="button outline small logout" onClick={logout}><LogOut size={17}/> Sign out</button>
    </aside><div className="workspace"><header className="workspace-head"><p className="workspace-label">{roleNames[user.role]}</p><h1>{user.name}</h1>{user.institution&&<p>{user.institution}</p>}<RoleIcon className="workspace-emblem" aria-hidden="true"/></header>
      <Routes>{menus.map(([,label,path,View])=><Route key={label} {...(path?{path}:{index:true})} element={<View/>}/>)}<Route path="*" element={<p>Workspace page not found.</p>}/></Routes>
    </div></main>;
}
