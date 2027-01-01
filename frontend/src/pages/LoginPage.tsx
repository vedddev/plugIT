import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Eye, EyeOff } from "lucide-react";
import { Brand } from "../components/Brand";
import { LoginBoard } from "../components/LoginBoard";
import { Button } from "../components/Button";
import { useAuth } from "../services/AuthContext";
import { auth } from "../services/auth";
import { inviteFromSearch } from "../services/invites";

export function LoginPage({ registerMode = false }: { registerMode?: boolean }) {
  const { signIn, register } = useAuth();
  const navigate = useNavigate(); const location = useLocation();
  const [name, setName] = useState(""); const [email, setEmail] = useState(""); const [password, setPassword] = useState(""); const [confirm, setConfirm] = useState("");
  const [show, setShow] = useState(false); const [error, setError] = useState<string | null>(null); const [loading, setLoading] = useState(false);
  const invite = inviteFromSearch(location.search);
  // Assume an invite is needed until the server says otherwise.
  const [inviteRequired, setInviteRequired] = useState(true);
  useEffect(() => { auth.registration().then((result) => setInviteRequired(result.invite_required)).catch(() => undefined); }, []);
  const needsInvite = registerMode && inviteRequired && !invite;
  async function submit(event: FormEvent) { event.preventDefault(); setError(null); if (registerMode && password !== confirm) { setError("Passwords do not match."); return; } setLoading(true); try { if (registerMode) await register(name, email, password, invite); else await signIn(email, password); navigate("/overview", { replace: true, state: location.state }); } catch (err) { setError(err instanceof Error ? err.message : "Unable to continue."); } finally { setLoading(false); } }
  return <div className="login"><div className="login__card"><Brand /><h1 className="login__title">{needsInvite ? "You need an invite" : registerMode ? "Create your account" : "Welcome back"}</h1><p className="login__description">{needsInvite ? "Ask the admin of this gateway for an invite link, then open it to create your account." : registerMode ? "You will use it to sign in to this gateway." : "Sign in to manage your AI gateway."}</p>{!needsInvite && <form onSubmit={submit} className="login__form">{registerMode && <label className="form-field"><span className="form-field__label">Name</span><input className="form-field__input" required value={name} onChange={e => setName(e.target.value)} autoComplete="name" /></label>}<label className="form-field"><span className="form-field__label">Email</span><input className="form-field__input" required type="email" value={email} onChange={e => setEmail(e.target.value)} autoComplete="email" /></label><label className="form-field"><span className="form-field__label">Password</span><div className="form-field__input-wrapper"><input className="form-field__input form-field__input--with-button" required minLength={8} type={show ? "text" : "password"} value={password} onChange={e => setPassword(e.target.value)} autoComplete={registerMode ? "new-password" : "current-password"} /><button type="button" className="form-field__clear" aria-label={show ? "Hide password" : "Show password"} onClick={() => setShow(!show)}>{show ? <EyeOff size={16}/> : <Eye size={16}/>}</button></div></label>{registerMode && <label className="form-field"><span className="form-field__label">Confirm password</span><input className="form-field__input" required type="password" value={confirm} onChange={e => setConfirm(e.target.value)} autoComplete="new-password" /></label>}{error && <div className="login__error" role="alert">{error}</div>}<Button variant="primary" type="submit" disabled={loading}>{loading ? "Please wait…" : registerMode ? "Create account" : "Sign in"}</Button></form>}<div className="login__hint">{registerMode ? <>Already have an account? <Link to="/login">Sign in</Link></> : inviteRequired ? <>Don&apos;t have an account? Ask the admin for an invite link.</> : <>First time here? <Link to="/register">Create the admin account</Link></>}</div></div><LoginBoard /></div>;
}
