import React,{useState} from 'react';
import {Link,useNavigate,useSearchParams} from 'react-router-dom';
import {ArrowRight,ShieldCheck} from 'lucide-react';
import {useApp} from './main';
import {api,errorText} from './api';

const titles={login:'Welcome back',register:'Create your account',forgot:'Recover your account',reset:'Set a new password'};
export function AuthPage({mode}){
  const {setUser,notify}=useApp();
  const navigate=useNavigate();
  const [params]=useSearchParams();
  const [role,setRole]=useState('college');
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [message,setMessage]=useState('');
  async function submit(event){
    event.preventDefault();
    setError('');setMessage('');setBusy(true);
    const body=Object.fromEntries(new FormData(event.currentTarget));
    if(mode==='reset') body.token=params.get('token');
    try{
      const {data}=await api.post('/auth/'+mode,body);
      if(mode==='login'){setUser(data);navigate('/dashboard');}
      else if(mode==='forgot') setMessage(data.message);
      else {notify(mode==='register'?'Account created. You can now sign in.':data.message);navigate('/login');}
    }catch(err){setError(errorText(err));}finally{setBusy(false);}
  }
  return <main className="wrap page auth-layout"><div className="auth-panel card">
    <span className="tile-icon"><ShieldCheck size={25}/></span>
    <h1>{titles[mode]}</h1>
    <p>{mode==='login'?'Sign in to your CertiChain workspace.':mode==='register'?'Register an institution or employer account.':mode==='forgot'?'Enter your account email to request a reset link.':'Choose a password with at least 12 characters.'}</p>
    <form onSubmit={submit} className="form">
      {mode==='register'&&<><label>Account type<select name="role" value={role} onChange={e=>setRole(e.target.value)}><option value="college">Institution administrator</option><option value="hr">Employer / recruiter</option></select></label><label>Full name<input name="name" autoComplete="name" required maxLength={160}/></label></>}
      {mode==='register'&&role==='college'&&<><label>Institution name<input name="institution" required maxLength={160}/></label><label>University name<input name="university" required maxLength={160}/></label></>}
      {mode!=='reset'&&<label>Email address<input type="email" name="email" placeholder="you@example.com" autoComplete="email" required maxLength={254}/></label>}
      {mode!=='forgot'&&<label>Password<input name="password" type="password" autoComplete={mode==='login'?'current-password':'new-password'} required minLength={mode==='login'?undefined:12} maxLength={128}/></label>}
      {mode==='login'&&<Link to="/forgot">Forgot password?</Link>}
      {error&&<p className="notice error" role="alert">{error}</p>}
      {message&&<p className="notice" role="status">{message}</p>}
      <button className="button primary" disabled={busy}>{busy?'Submitting…':{login:'Log in',register:'Create account',forgot:'Request reset link',reset:'Update password'}[mode]} <ArrowRight size={17}/></button>
    </form>
    <p className="auth-foot">{mode==='login'?<>New to CertiChain? <Link to="/register">Create an account</Link></>:<> <Link to="/login">Back to login</Link>{mode==='register'&&<> · Students receive access from their institution.</>}</>}</p>
  </div></main>;
}