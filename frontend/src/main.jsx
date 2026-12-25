import React, {createContext,lazy,Suspense,useContext,useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter,Link,Route,Routes,Navigate,useLocation} from 'react-router-dom';
import {ArrowUpRight,Blocks,Menu,Moon,Sun,X} from 'lucide-react';
import {api,errorText} from './api';
import {Landing} from './landing';
const Verify = lazy(() => import('./verify').then(module => ({default:module.Verify})));
import {AuthPage} from './auth';
const Dashboard = lazy(() => import('./dashboard').then(module => ({default:module.Dashboard})));
import './style.css';

export const Context = createContext(null);
export const useApp = () => useContext(Context);

export function Brand() {
  return <Link className="brand" to="/"><span className="brand-icon"><Blocks size={22}/></span>Certi<span>Chain</span></Link>;
}

function Header() {
  const {user,dark,toggle} = useApp();
  const [open,setOpen] = useState(false);
  const location = useLocation();
  useEffect(()=>setOpen(false),[location]);
  return <header className="top"><div className="wrap top-inner">
    <Brand/>
    <nav className={open?'nav open':'nav'} aria-label="Primary">
      <Link className={location.pathname==='/verify'?'selected':''} to="/verify">Verify certificate</Link>
      <Link to="/#how">How it works</Link>
      <Link to="/#features">Features</Link>
    </nav>
    <div className="top-actions"><button className="icon theme" title={dark?'Light mode':'Dark mode'} onClick={toggle}>{dark?<Sun size={18}/>:<Moon size={18}/>}</button>
      {user?<Link className="button primary" to="/dashboard">Dashboard <ArrowUpRight size={16}/></Link>:<><Link className="login-link" to="/login">Log in</Link><Link className="button primary top-cta" to="/register">Get started <ArrowUpRight size={16}/></Link></>}
      <button className="icon menu" aria-label="Toggle navigation" aria-expanded={open} onClick={()=>setOpen(!open)}>{open?<X/>:<Menu/>}</button>
    </div>
  </div></header>;
}

function App() {
  const [user,setUser] = useState(undefined);
  const [dark,setDark] = useState(()=>localStorage.getItem('certichain-theme')!=='light');
  const [toast,setToast] = useState(null);
  const location = useLocation();
  useEffect(()=>{api.get('/auth/me').then(r=>setUser(r.data)).catch(()=>setUser(null));},[]);
  useEffect(()=>{document.documentElement.dataset.theme=dark?'dark':'light'; localStorage.setItem('certichain-theme',dark?'dark':'light');},[dark]);
  useEffect(()=>{if (!toast) return; const timer=setTimeout(()=>setToast(null),4500); return ()=>clearTimeout(timer);},[toast]);
  useEffect(()=>{
    if (location.hash) requestAnimationFrame(()=>document.getElementById(location.hash.slice(1))?.scrollIntoView({behavior:'smooth'}));
    else window.scrollTo(0,0);
  },[location.pathname,location.hash]);
  const notify=(message,kind='success')=>setToast({message,kind});
  const logout=async()=>{try{await api.post('/auth/logout');setUser(null);notify('Signed out');}catch(error){notify(errorText(error),'error');}};
  return <Context.Provider value={{user,setUser,dark,toggle:()=>setDark(!dark),notify,logout}}>
    <Header/>
    <Suspense fallback={<p className="wrap loading">Loading page…</p>}><Routes>
      <Route path="/" element={<Landing/>}/>
      <Route path="/verify" element={<Verify/>}/>
      {['login','register','forgot','reset'].map(mode=><Route key={mode} path={'/'+mode} element={<AuthPage key={mode} mode={mode}/>}/>)}
      <Route path="/dashboard/*" element={user===undefined?<p className="wrap loading">Loading your workspace…</p>:user?<Dashboard/>:<Navigate replace to="/login"/>}/>
      <Route path="*" element={<main className="wrap page"><h1>Page not found</h1><Link className="button primary" to="/">Back to home</Link></main>}/>
    </Routes></Suspense>
    {toast&&<div className={'toast '+toast.kind} role="status">{toast.message}<button className="icon" aria-label="Dismiss" onClick={()=>setToast(null)}><X size={16}/></button></div>}
  </Context.Provider>;
}
createRoot(document.getElementById('root')).render(<BrowserRouter><App/></BrowserRouter>);