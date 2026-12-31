import React,{useEffect,useMemo,useState} from 'react'
import {Routes,Route,Link,useNavigate} from 'react-router-dom'
import {LineChart,Line,XAxis,YAxis,Tooltip,BarChart,Bar,PieChart,Pie,Cell,ResponsiveContainer} from 'recharts'
import {Search,ShoppingBag,Heart,ShieldCheck,User,Menu,X,ArrowRight,ChevronRight,
  Sparkles,Zap,Truck,RotateCcw,Headphones,Star,CheckCircle2,Mail} from 'lucide-react'

const formatINR = (value) => new Intl.NumberFormat('en-IN',{
  style:'currency',currency:'INR',minimumFractionDigits:0,maximumFractionDigits:2
}).format(Number(value||0))

const api=async(path,opt={})=>{
  const token=localStorage.getItem('token')
  const r=await fetch(path,{...opt,headers:{'Content-Type':'application/json',...(opt.headers||{}),...(token?{Authorization:`Bearer ${token}`}:{})}})
  if(!r.ok){let d={};try{d=await r.json()}catch{};throw new Error(d.detail||'Request failed')}
  return r.json()
}

function Nav({user,logout}){
  const [open,setOpen]=useState(false)
  return <nav className="premium-nav">
    <Link to="/" className="premium-brand" aria-label="SafePay Shop">
      <span className="brand-mark"><ShieldCheck size={20}/></span>
      <span>SafePay <b>Shop</b></span>
    </Link>
    <button className="mobile-menu" onClick={()=>setOpen(!open)} aria-label="Toggle menu">{open?<X/>:<Menu/>}</button>
    <div className={`premium-links ${open?'open':''}`}>
      <Link to="/" onClick={()=>setOpen(false)}>Home</Link>
      <a href="#products" onClick={()=>setOpen(false)}>Products</a>
      <a href="#categories" onClick={()=>setOpen(false)}>Categories</a>
      <a href="#offers" onClick={()=>setOpen(false)}>Offers</a>
      <a href="#about" onClick={()=>setOpen(false)}>About</a>
    </div>
    <div className="nav-actions">
      <button className="icon-button" aria-label="Search" onClick={()=>document.querySelector('.catalog-search')?.focus()}><Search size={19}/></button>
      {user?.role==='customer'&&<Link className="icon-button" to="/orders" aria-label="Orders"><User size={19}/></Link>}
      {user?.role==='customer'&&<Link className="cart-button" to="/cart"><ShoppingBag size={19}/><span>Cart</span></Link>}
      {user?.role==='admin'&&<Link className="cart-button" to="/admin">Admin</Link>}
      {!user&&<><Link className="login-button" to="/auth">Log in</Link><Link className="register-button" to="/auth">Create account</Link></>}
      {user&&<button className="login-button" onClick={logout}>Log out</button>}
    </div>
  </nav>
}

function Auth({setUser}){
  const [mode,setMode]=useState('login'),[form,setForm]=useState({name:'',email:'',password:''}),[error,setError]=useState('')
  const navigate=useNavigate()
  const submit=async(e)=>{
    e.prevent.preventDefault();setError('')
    try{const d=await api(`/api/auth/${mode}`,{method:'POST',body:JSON.stringify(form)})
      localStorage.setItem('token',d.access_token);setUser(d.user);navigate(d.user.role==='admin'?'/admin':'/')
    }catch(e){setError(e.message)}
  }
  return <div className="container"><form className="card auth" onSubmit={submit}>
    <h1>{mode==='login'?'Welcome back':'Create account'}</h1>
    {mode==='register'&&<input placeholder="Name" value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/>}
    <input style={{marginTop:10}} placeholder="Email" type="email" value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/>
    <input style={{marginTop:10}} placeholder="Password" type="password" value={form.password} onChange={e=>setForm({...form,password:e.target.value})}/>
    {error&&<p style={{color:'#dc3b4b'}}>{error}</p>}
    <button className="primary" style={{width:'100%',marginTop:14}}>{mode==='login'?'Login':'Register'}</button>
    <button type="button" className="secondary" style={{width:'100%',marginTop:8}} onClick={()=>setMode(mode==='login'?'register':'login')}>
      {mode==='login'?'Need an account? Register':'Already registered? Login'}
    </button>
  </form></div>
}

function Shop(){
  const [products,setProducts]=useState([]),[search,setSearch]=useState(''),[category,setCategory]=useState(''),[toast,setToast]=useState('')
  const [wishlist,setWishlist]=useState(()=>JSON.parse(localStorage.getItem('wishlist')||'[]'))
  const [seconds,setSeconds]=useState(14762)
  const load=()=>api(`/api/products?search=${encodeURIComponent(search)}&category=${encodeURIComponent(category)}`).then(setProducts).catch(console.error)
  useEffect(()=>{load()},[category])
  useEffect(()=>{const t=setInterval(()=>setSeconds(s=>s>0?s-1:86400),1000);return()=>clearInterval(t)},[])
  const add=async(p)=>{try{await api('/api/cart',{method:'POST',body:JSON.stringify({product_id:p.id,quantity:1,action:'add'})});setToast(`${p.name} added to cart`);setTimeout(()=>setToast(''),2200)}catch(e){setToast(e.message)}}
  const toggleWishlist=(id)=>{const next=wishlist.includes(id)?wishlist.filter(x=>x!==id):[...wishlist,id];setWishlist(next);localStorage.setItem('wishlist',JSON.stringify(next))}
  const categoryItems=[
    ['electronics','Electronics','₿','Latest technology'],['apparel','Fashion','◈','Modern essentials'],
    ['home','Home & Living','⌂','Elevated everyday'],['gift_cards','Gift Cards','◇','Perfect presents'],
    ['sports','Sports','↗','Move better'],['beauty','Beauty','✦','Daily rituals']
  ]
  const time=[Math.floor(seconds/3600),Math.floor((seconds%3600)/60),seconds%60]
  return <main className="storefront">
    <section className="hero">
      <div className="hero-glow hero-glow-one"/><div className="hero-glow hero-glow-two"/>
      <div className="hero-grid">
        <div className="hero-copy reveal">
          <div className="eyebrow"><Sparkles size={15}/> AI-powered secure commerce</div>
          <h1>Shop smarter.<br/><span>Pay safer.</span></h1>
          <p>Discover exceptional products protected by intelligent, real-time fraud detection on every transaction.</p>
          <div className="hero-actions"><a className="hero-primary" href="#products">Explore products <ArrowRight size={18}/></a><a className="hero-secondary" href="#security"><ShieldCheck size={18}/> Secure shopping</a></div>
          <div className="hero-proof"><div className="avatar-stack"><span>A</span><span>M</span><span>J</span></div><div><div className="proof-stars">★★★★★</div><small>Trusted by 12,000+ shoppers</small></div></div>
        </div>
        <div className="hero-visual reveal">
          <div className="orbit orbit-one"/><div className="orbit orbit-two"/>
          <div className="hero-device">
            <div className="device-top"><span/><span/><span/></div>
            <div className="device-image"><img src="https://picsum.photos/seed/premium-headphones/700/700" alt="Premium headphones"/></div>
            <div className="device-info"><div><small>Editor's pick</small><h3>Nova Studio</h3></div><strong>{formatINR(149)}</strong></div>
          </div>
          <div className="floating-status status-risk"><ShieldCheck size={18}/><div><small>Payment protection</small><strong>AI verified</strong></div></div>
          <div className="floating-status status-score"><Zap size={18}/><div><small>Risk score</small><strong>Low · 8%</strong></div></div>
        </div>
      </div>
    </section>

    <section className="trust-strip" id="security">
      <div><ShieldCheck/><span><strong>AI fraud protection</strong><small>Real-time transaction analysis</small></span></div>
      <div><Truck/><span><strong>Free express delivery</strong><small>On orders over {formatINR(100)}</small></span></div>
      <div><RotateCcw/><span><strong>Easy 30-day returns</strong><small>Hassle-free returns</small></span></div>
      <div><Headphones/><span><strong>24/7 premium support</strong><small>Always here to help</small></span></div>
    </section>

    <section className="home-section" id="categories">
      <div className="section-heading"><div><span className="section-kicker">Shop by category</span><h2>Made for every lifestyle</h2></div><a href="#products">View all <ChevronRight size={17}/></a></div>
      <div className="category-grid">{categoryItems.map(([id,title,icon,sub])=><button key={id} className={`category-card category-${id}`} onClick={()=>{setCategory(id);document.getElementById('products')?.scrollIntoView({behavior:'smooth'})}}>
        <span className="category-icon">{icon}</span><div><h3>{title}</h3><p>{sub}</p></div><ChevronRight className="category-arrow"/>
      </button>)}</div>
    </section>

    <section className="home-section catalog-section" id="products">
      <div className="section-heading"><div><span className="section-kicker">Curated for you</span><h2>{category?'Explore '+category.replaceAll('_',' '):'Featured products'}</h2></div></div>
      <div className="catalog-tools">
        <label className="search-box"><Search size={18}/><input className="catalog-search" placeholder="Search premium products..." value={search} onChange={e=>setSearch(e.target.value)} onKeyUp={e=>e.key==='Enter'&&load()}/><button onClick={load}>Search</button></label>
        <select value={category} onChange={e=>setCategory(e.target.value)}><option value="">All categories</option>{categoryItems.map(([id,title])=><option value={id} key={id}>{title}</option>)}</select>
      </div>
      <div className="premium-grid">{products.map((p,index)=><article className="premium-product" key={p.id}>
        <div className="product-media"><span className="product-badge">{index%3===0?'Bestseller':index%3===1?'New':'Popular'}</span><button className={`wish-button ${wishlist.includes(p.id)?'active':''}`} onClick={()=>toggleWishlist(p.id)} aria-label="Wishlist"><Heart size={18} fill={wishlist.includes(p.id)?'currentColor':'none'}/></button><img src={p.image_url} alt={p.name}/></div>
        <div className="product-content"><div className="product-meta"><span>{p.category.replaceAll('_',' ')}</span><span className="rating"><Star size={13} fill="currentColor"/> {(4.4+(p.id%6)/10).toFixed(1)}</span></div><h3>{p.name}</h3><p>{p.description}</p><div className="product-bottom"><div><strong>{formatINR(p.price)}</strong><small>{p.stock>20?'In stock':'Only '+p.stock+' left'}</small></div><button onClick={()=>add(p)} aria-label={`Add ${p.name} to cart`}><ShoppingBag size={18}/></button></div></div>
      </article>)}</div>
      {!products.length&&<div className="empty-products"><div className="skeleton-grid">{[1,2,3,4].map(n=><div className="skeleton-card" key={n}/>)}</div></div>}
    </section>

    <section className="offer-banner" id="offers"><div className="offer-copy"><span className="section-kicker">Private sale · Ends soon</span><h2>Unlock 30% off<br/>your next upgrade</h2><p>Save on selected technology, fashion, and home essentials.</p><a href="#products">Shop the sale <ArrowRight size={17}/></a></div><div className="countdown"><div><strong>{String(time[0]).padStart(2,'0')}</strong><small>Hours</small></div><b>:</b><div><strong>{String(time[1]).padStart(2,'0')}</strong><small>Minutes</small></div><b>:</b><div><strong>{String(time[2]).padStart(2,'0')}</strong><small>Seconds</small></div></div></section>

    <section className="home-section" id="about"><div className="section-heading"><div><span className="section-kicker">Why SafePay</span><h2>Shopping confidence, built in</h2></div></div><div className="testimonial-grid">
      {[['AR','“The checkout was incredibly smooth. It feels like the site was already a step ahead of every risk.”','Alex Rivera','Verified buyer'],['MK','“Premium products, beautiful interface, and I love seeing payment security happen in real time.”','Maya Kim','Verified buyer'],['JL','“Fast delivery, easy returns, and an experience that feels genuinely modern and trustworthy.”','Jordan Lee','Verified buyer']].map(([initial,quote,name,role])=><article className="testimonial" key={name}><div className="proof-stars">★★★★★</div><blockquote>{quote}</blockquote><div className="testimonial-author"><span>{initial}</span><div><strong>{name}</strong><small><CheckCircle2 size={12}/> {role}</small></div></div></article>)}
    </div></section>

    <section className="newsletter"><div><Mail size={24}/><div><h3>Join the SafePay circle</h3><p>Early access, private offers, and curated recommendations.</p></div></div><form onSubmit={e=>{e.prevent.preventDefault();setToast('Welcome to the SafePay circle')}}><input type="email" required placeholder="Email address"/><button>Subscribe <ArrowRight size={16}/></button></form></section>

    <footer className="premium-footer"><div className="footer-brand"><div className="premium-brand"><span className="brand-mark"><ShieldCheck size={20}/></span><span>SafePay <b>Shop</b></span></div><p>Premium commerce with intelligent protection.</p></div><div><strong>Shop</strong><a href="#products">All products</a><a href="#categories">Categories</a><a href="#offers">Offers</a></div><div><strong>Company</strong><a href="#about">About</a><a href="#about">Security</a><a href="#about">Contact</a></div><div><strong>Customer care</strong><a href="/orders">Track order</a><a href="#about">Returns</a><a href="#about">Support</a></div><div className="footer-bottom"><span>© 2026 SafePay Shop</span><span>Privacy · Terms · PCI-aware checkout</span></div></footer>
    {toast&&<div className="premium-toast"><CheckCircle2 size={18}/>{toast}</div>}
  </main>
}

function Cart(){
  const [items,setItems]=useState([]),[checkout,setCheckout]=useState(false),[form,setForm]=useState({shipping_address:'',billing_address:'',email:'',phone:'',billing_country:'US',shipping_country:'US',ip:'10.0.0.1',device_id:'browser-demo',card_number:'4242 4242 4242 4242',expiry:'12/30',cvv:'123',card_name:'Demo Customer',cart_to_checkout_ms:12000}),[result,setResult]=useState(null),[error,setError]=useState('')
  const load=()=>api('/api/cart').then(setItems).catch(setError)
  useEffect(()=>{load()},[])
  const qty=async(i,q)=>{await api('/api/cart',{method:'POST',body:JSON.stringify({product_id:i.product.id,quantity:q,action:q<1?'remove':'add'})});load()}
  const submit=async(e)=>{
    e.preventDefault();setError('')
    try{const r=await api('/api/checkout',{method:'POST',body:JSON.stringify(form)});setResult(r);load()}catch(e){setError(e.message)}
  }
  const total=items.reduce((s,i)=>s+i.product.price*i.quantity,0)
  return <div className="container">{result?<div className="card" style={{maxWidth:620,margin:'30px auto',textAlign:'center'}}><h1>{result.decision==='APPROVE'?'Approved':result.decision==='REVIEW'?'Needs Verification':'Declined'}</h1><p>{result.message}</p><p>Risk score: <strong>{result.risk_score}</strong></p><button className="primary" onClick={()=>{setResult(null);setCheckout(false)}}>Continue shopping</button></div>:
  <div className="checkout-grid"><div className="card"><h2>Cart</h2>{items.length?items.map(i=><div className="cart-row" key={i.product.id}><img src={i.product.image_url}/><div className="info"><strong>{i.product.name}</strong><div className="muted">{formatINR(i.product.price)}</div></div><input type="number" min="1" style={{width:64,padding:8}} value={i.quantity} onChange={e=>qty(i,+e.target.value)}/><button className="secondary" onClick={()=>qty(i,0)}>Remove</button></div>):<p className="muted">Your cart is empty.</p>}<h3>Total: {formatINR(total)}</h3></div>
  <div className="card"><h2>Checkout</h2>{error&&<p style={{color:'#dc3b4b'}}>{error}</p>}<form className="form" onSubmit={submit}>
  {['shipping_address','billing_address','email','phone','card_number','expiry','cvv','card_name'].map(k=><input key={k} required={k!=='phone'} type={k==='email'?'email':'text'} placeholder={k.replaceAll('_',' ').toUpperCase()} value={form[k]} onChange={e=>setForm({...form,[k]:e.target.value})}/>)}
  <div style={{display:'grid',gridTemplateColumns:'1fr 1fr',gap:8}}><input value={form.billing_country} onChange={e=>setForm({...form,billing_country:e.target.value})} placeholder="Billing country"/><input value={form.shipping_country} onChange={e=>setForm({...form,shipping_country:e.target.value})} placeholder="Shipping country"/></div>
  <input value={form.device_id} onChange={e=>setForm({...form,device_id:e.target.value})} placeholder="Device ID"/><button className="primary" disabled={!items.length}>Place mock payment</button></form></div></div>}</div>
}

function Orders(){
  const [orders,setOrders]=useState([])
  useEffect(()=>{api('/api/orders').then(setOrders)},[])
  return <div className="container"><h1>Order history</h1><div className="card table-wrap"><table className="table"><thead><tr><th>Order</th><th>Date</th><th>Amount</th><th>Status</th></tr></thead><tbody>{orders.map(o=><tr key={o.id}><td>#{o.id}</td><td>{new Date(o.created_at).toLocaleString()}</td><td>{formatINR(o.amount)}</td><td><span className={`badge ${o.decision==='APPROVE'?'low':o.decision==='REVIEW'?'medium':'critical'}`}>{o.decision}</span></td></tr>)}</tbody></table></div></div>
}

function Admin(){
  const [tab,setTab]=useState('Overview'),[dark,setDark]=useState(false)
  const tabs=['Overview','Transactions','Review','Rules','Lists','Customers','Alerts','Model','Audit','Simulator']
  return <div className={dark?'dark':''}><div className="nav"><div className="brand">SafePay <span>Admin</span></div><button className="secondary" onClick={()=>setDark(!dark)}>{dark?'Light':'Dark'} mode</button></div>
  <div className="admin-layout"><aside className="sidebar">{tabs.map(t=><button key={t} className={tab===t?'active':''} onClick={()=>setTab(t)}>{t}</button>)}</aside><main className="container" style={{width:'100%'}}>{tab==='Overview'&&<Overview/>}{tab==='Transactions'&&<Transactions/>}{tab==='Review'&&<Review/>}{tab==='Rules'&&<Rules/>}{tab==='Lists'&&<Lists/>}{tab==='Customers'&&<Customers/>}{tab==='Alerts'&&<Alerts/>}{tab==='Model'&&<Model/>}{tab==='Audit'&&<Audit/>}{tab==='Simulator'&&<Simulator/>}</main></div></div>
}

function Overview(){
  const [kpi,setKpi]=useState({}),[series,setSeries]=useState([]),[rules,setRules]=useState([]),[live,setLive]=useState([])
  useEffect(()=>{
    api('/api/stats/overview').then(setKpi);api('/api/stats/timeseries').then(setSeries);api('/api/stats/rules').then(setRules)
    api('/api/fraud/transactions?per_page=8').then(d=>setLive(d.items))
    const proto=location.protocol==='https:'?'wss':'ws';const ws=new WebSocket(`${proto}://${location.host}/ws/transactions`)
    ws.onmessage=e=>{const x=JSON.parse(e.data);setLive(l=>[x,...l].slice(0,8))}
    return ()=>ws.close()
  },[])
  return <><h1>Fraud overview</h1><div className="kpis">{[
    ['Transactions',kpi.total],['Approval',`${kpi.approval_rate||0}%`],['Decline',`${kpi.decline_rate||0}%`],
    ['In review',kpi.review],['Blocked amount',formatINR(kpi.fraud_amount_blocked||0)],
    ['Blocked customers',kpi.blocked_customers||0],['Avg risk',kpi.average_risk],
  ].map(x=><div className="kpi" key={x[0]}>{x[0]}<strong>{x[1]??0}</strong></div>)}</div>
  <div className="charts" style={{marginTop:14}}>
    <div className="card"><h3>Transactions per hour</h3><ResponsiveContainer width="100%" height={230}><LineChart data={series}><XAxis dataKey="time" hide/><YAxis/><Tooltip/><Line dataKey="approved" stroke="#18a058"/><Line dataKey="review" stroke="#e6a400"/><Line dataKey="declined" stroke="#dc3b4b"/></LineChart></ResponsiveContainer></div>
    <div className="card"><h3>Top triggered rules</h3><ResponsiveContainer width="100%" height={230}><BarChart data={rules}><XAxis dataKey="rule" hide/><YAxis/><Tooltip/><Bar dataKey="count" fill="#6262d8"/></BarChart></ResponsiveContainer></div>
  </div><div className="card" style={{marginTop:14}}><h3>Live transaction feed</h3>{live.map((x,i)=><div className="live-item" key={x.id||i}><span>#{x.id} · {formatINR(x.amount||0)}</span><span className={`badge ${(x.risk_level||'LOW').toLowerCase()}`}>{x.risk_level||'LOW'} · {x.decision||'APPROVE'}</span></div>)}</div></>
}

function Transactions(){
  const [rows,setRows]=useState([]),[search,setSearch]=useState(''),[decision,setDecision]=useState(''),[detail,setDetail]=useState(null)
  const load=()=>api(`/api/fraud/transactions?per_page=50&search=${encodeURIComponent(search)}&decision=${decision}`).then(d=>setRows(d.items))
  useEffect(()=>{load()},[decision])
  const open=async id=>setDetail(await api(`/api/fraud/transactions/${id}`))
  const exportCsv=()=>{const s=['id,user,amount,risk,decision',...rows.map(r=>[r.id,r.user_email,r.amount,r.risk_score,r.decision].join(','))].join('\n');const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([s],{type:'text/csv'}));a.download='transactions.csv';a.click()}
  return <><div style={{display:'flex',justifyContent:'space-between',alignItems:'center'}}><h1>Transactions</h1><button className="secondary" onClick={exportCsv}>Export CSV</button></div><div className="toolbar"><input placeholder="Search IP, email, or card" value={search} onChange={e=>setSearch(e.target.value)} onKeyUp={e=>e.key==='Enter'&&load()}/><select value={decision} onChange={e=>setDecision(e.target.value)}><option value="">All decisions</option><option>APPROVE</option><option>REVIEW</option><option>DECLINE</option></select></div>
  <div className="card table-wrap"><table className="table"><thead><tr><th>ID</th><th>Customer</th><th>Amount</th><th>Risk</th><th>Decision</th><th>IP</th><th>Time</th></tr></thead><tbody>{rows.map(r=><tr key={r.id} onClick={()=>open(r.id)} style={{cursor:'pointer'}}><td>#{r.id}</td><td>{r.user_email}</td><td>{formatINR(r.amount)}</td><td>{r.risk_score}</td><td><span className={`badge ${r.risk_level.toLowerCase()}`}>{r.risk_level}</span></td><td>{r.ip}</td><td>{new Date(r.created_at).toLocaleTimeString()}</td></tr>)}</tbody></table></div>
  {detail&&<div className="drawer-backdrop" onClick={()=>setDetail(null)}><aside className="drawer" onClick={e=>e.stopPropagation()}><button className="secondary" onClick={()=>setDetail(null)}>Close</button><h2>Transaction #{detail.transaction.id}</h2><p><strong>{formatINR(detail.transaction.amount)}</strong> · {detail.transaction.user_email}</p><p>Risk: {detail.transaction.risk_score} · {detail.transaction.decision}</p><h3>Triggered rules</h3>{detail.transaction.reasons.map(r=><p key={r.rule_id}><b>{r.rule_id}</b> +{r.points}<br/><span className="muted">{r.description}</span></p>)}<h3>Related timeline</h3>{detail.timeline.map(t=><div className="live-item" key={t.id}><span>#{t.id} · {formatINR(t.amount)}</span><span>{t.decision}</span></div>)}</aside></div>}</>
}

function Review(){
  const [rows,setRows]=useState([]),[notes,setNotes]=useState({})
  const load=()=>api('/api/review/queue').then(setRows)
  useEffect(()=>{load()},[])
  const decide=async(tx,decision)=>{await api(`/api/review/${tx}/decision`,{method:'POST',body:JSON.stringify({decision,notes:notes[tx]||''})});load()}
  return <><h1>Manual review queue</h1>{rows.length?rows.map(r=><div className="card" style={{marginBottom:12}} key={r.case_id}><div style={{display:'flex',justifyContent:'space-between'}}><div><b>Transaction #{r.transaction.id}</b><p className="muted">{formatINR(r.transaction.amount)} · Risk {r.transaction.risk_score}</p></div><span className="badge high">{r.transaction.risk_level}</span></div><textarea style={{width:'100%',margin:'10px 0',padding:10}} placeholder="Analyst notes" value={notes[r.transaction.id]||''} onChange={e=>setNotes({...notes,[r.transaction.id]:e.target.value})}/><button className="success" onClick={()=>decide(r.transaction.id,'APPROVE')}>Approve</button>{' '}<button className="danger" onClick={()=>decide(r.transaction.id,'DECLINE')}>Decline</button>{' '}<button className="secondary" onClick={()=>decide(r.transaction.id,'ESCALATE')}>Escalate</button></div>):<div className="card">The review queue is empty.</div>}</>
}

function Rules(){
  const [rules,setRules]=useState([]),[settings,setSettings]=useState({})
  const load=()=>{api('/api/fraud/rules').then(setRules);api('/api/fraud/settings').then(setSettings)}
  useEffect(()=>{load()},[])
  const save=async(r)=>api(`/api/fraud/rules/${r.id}`,{method:'PUT',body:JSON.stringify({weight:r.weight,enabled:r.enabled,params:r.params})}).then(load)
  const saveSettings=()=>api('/api/fraud/settings',{method:'PUT',body:JSON.stringify(settings)}).then(load)
  return <><h1>Rules and scoring</h1><div className="card"><table className="table"><thead><tr><th>Rule</th><th>Enabled</th><th>Weight</th><th>Parameters</th><th></th></tr></thead><tbody>{rules.map((r,i)=><tr key={r.id}><td><b>{r.name}</b><br/><span className="muted">{r.id}</span></td><td><input type="checkbox" checked={r.enabled} onChange={e=>setRules(rs=>rs.map((x,j)=>j===i?{...x,enabled:e.target.checked}:x))}/></td><td><input type="number" value={r.weight} style={{width:70}} onChange={e=>setRules(rs=>rs.map((x,j)=>j===i?{...x,weight:+e.target.value}:x))}/></td><td><input value={JSON.stringify(r.params)} style={{width:180}} onChange={e=>{try{setRules(rs=>rs.map((x,j)=>j===i?{...x,params:JSON.parse(e.target.value)}:x))}catch{}}}/></td><td><button className="secondary" onClick={()=>save(r)}>Save</button></td></tr>)}</tbody></table></div>
  <div className="card" style={{marginTop:14}}><h3>Decision and blend settings</h3><div className="toolbar">{[['rules_weight','Rules weight'],['ml_weight','ML weight'],['low_threshold','Low threshold'],['review_threshold','Review threshold'],['critical_threshold','Critical threshold'],['auto_block_threshold','Auto-block score']].map(([k,l])=><input key={k} aria-label={l} title={l} value={settings[k]||''} onChange={e=>setSettings({...settings,[k]:e.target.value})}/>)}</div><p className="muted">Customer accounts are blocked when a checkout score meets the auto-block score. Admins can unblock them from Customers.</p><button className="primary" onClick={saveSettings}>Save settings</button></div></>
}

function Lists(){
  const [block,setBlock]=useState([]),[allow,setAllow]=useState([]),[kind,setKind]=useState('ip'),[value,setValue]=useState(''),[reason,setReason]=useState('')
  const load=()=>{api('/api/blocklist').then(setBlock);api('/api/allowlist').then(setAllow)}
  useEffect(()=>{load()},[])
  const add=async(list)=>{await api(`/api/${list}`,{method:'POST',body:JSON.stringify({kind,value,reason})});setValue('');load()}
  const del=async(list,id)=>{await api(`/api/${list}/${id}`,{method:'DELETE'});load()}
  return <><h1>Blocklist and allowlist</h1><div className="card"><div className="toolbar"><select value={kind} onChange={e=>setKind(e.target.value)}><option value="ip">IP</option><option value="email">Email</option><option value="card">Card fingerprint</option><option value="device">Device</option><option value="customer">Customer</option></select><input placeholder="Value" value={value} onChange={e=>setValue(e.target.value)}/><input placeholder="Reason" value={reason} onChange={e=>setReason(e.target.value)}/><button className="danger" onClick={()=>add('blocklist')}>Block</button><button className="success" onClick={()=>add('allowlist')}>Allow</button></div></div>
  <div className="charts" style={{marginTop:14}}><div className="card"><h3>Blocklist</h3>{block.map(x=><div className="live-item" key={x.id}><span>{x.kind}: {x.value}</span><button className="secondary" onClick={()=>del('blocklist',x.id)}>Remove</button></div>)}</div><div className="card"><h3>Allowlist</h3>{allow.map(x=><div className="live-item" key={x.id}><span>{x.kind}: {x.value}</span><button className="secondary" onClick={()=>del('allowlist',x.id)}>Remove</button></div>)}</div></div></>
}

function Customers(){
  const [rows,setRows]=useState([])
  const load=()=>api('/api/customers').then(setRows)
  useEffect(()=>{load()},[])
  const unblock=async(id)=>{await api(`/api/blocklist/${id}`,{method:'DELETE'});load()}
  return <><h1>Customers</h1><div className="card table-wrap"><table className="table"><thead><tr><th>Name</th><th>Email</th><th>Account age</th><th>Orders</th><th>Lifetime value</th><th>Avg risk</th><th>Flags</th><th>Account</th></tr></thead><tbody>{rows.map(r=><tr key={r.id}><td>{r.name}</td><td>{r.email}</td><td>{r.account_age_hours} h</td><td>{r.total_orders}</td><td>{formatINR(r.lifetime_value)}</td><td>{r.average_risk}</td><td>{r.previous_flags}</td><td>{r.blocked?<><span className="badge critical">Blocked</span>{' '}<button className="secondary" onClick={()=>unblock(r.blocklist_id)}>Unblock</button></>:<span className="badge low">Active</span>}</td></tr>)}</tbody></table></div></>
}

function Alerts(){
  const [rows,setRows]=useState([])
  useEffect(()=>{api('/api/alerts').then(setRows)},[])
  return <><h1>Alerts</h1>{rows.length?rows.map(r=><div className="card" style={{marginBottom:10,borderLeft:'4px solid '+(r.severity==='critical'?'#dc3b4b':'#e6a400')}} key={r.id||r.title}><b>{r.title}</b><p className="muted">{r.message}</p></div>):<div className="card">No active alerts.</div>}</>
}

function Model(){
  const [m,setM]=useState(null),[result,setResult]=useState('')
  useEffect(()=>{api('/api/stats/model').then(setM)},[])
  const retrain=async()=>{setResult('Training...');try{const d=await api('/api/fraud/model/retrain',{method:'POST'});setResult('Retrained');setM(d.metrics)}catch(e){setResult(e.message)}}
  return <><div style={{display:'flex',justifyContent:'space-between'}}><h1>Model performance</h1><button className="primary" onClick={retrain}>Retrain model</button></div>{result&&<p>{result}</p>}<div className="kpis">{m&&[['Precision',m.precision],['Recall',m.recall],['F1',m.f1],['ROC-AUC',m.roc_auc],['False positives',m.false_positive_rate],['Training size','22,000']].map(x=><div className="kpi" key={x[0]}>{x[0]}<strong>{x[1]}</strong></div>)}</div>
  <div className="charts" style={{marginTop:14}}><div className="card"><h3>Feature importance</h3><ResponsiveContainer width="100%" height={260}><BarChart data={m?.feature_importance||[]} layout="vertical"><XAxis type="number"/><YAxis type="category" dataKey="feature" width={150}/><Tooltip/><Bar dataKey="importance" fill="#6262d8"/></BarChart></ResponsiveContainer></div><div className="card"><h3>Confusion matrix</h3>{m&&<table className="table"><tbody><tr><td>True negative</td><td>{m.confusion_matrix[0][0]}</td></tr><tr><td>False positive</td><td>{m.confusion_matrix[0][1]}</td></tr><tr><td>False negative</td><td>{m.confusion_matrix[1][0]}</td></tr><tr><td>True positive</td><td>{m.confusion_matrix[1][1]}</td></tr></tbody></table>}</div></div></>
}

function Audit(){
  const [rows,setRows]=useState([])
  useEffect(()=>{api('/api/audit').then(setRows)},[])
  return <><h1>Audit log</h1><div className="card table-wrap"><table className="table"><thead><tr><th>Time</th><th>User</th><th>Action</th><th>Target</th><th>Before</th><th>After</th></tr></thead><tbody>{rows.map(r=><tr key={r.id}><td>{new Date(r.created_at).toLocaleString()}</td><td>{r.user_id}</td><td>{r.action}</td><td>{r.target}</td><td>{r.before}</td><td>{r.after}</td></tr>)}</tbody></table></div></>
}

function Simulator(){
  const [output,setOutput]=useState(null)
  const run=async(s)=>{setOutput({scenario:s,count:'Running...'});setOutput(await api(`/api/fraud/simulate/${s}`,{method:'POST'}) )}
  const scenarios=[['normal','Normal traffic'],['card-testing','Card-testing attack'],['velocity','Velocity attack'],['account-takeover','Account takeover'],['stolen-card-burst','Stolen-card burst']]
  return <><h1>Fraud attack simulator</h1><p className="muted">Generate realistic transactions through the live scoring pipeline.</p><div className="sim-grid">{scenarios.map(([id,label])=><button className="card" key={id} onClick={()=>run(id)}>{label}</button>)}</div>{output&&<div className="card" style={{marginTop:14}}><h3>{output.scenario||'Simulation'}</h3><p>Generated: {output.count}</p>{output.transactions&&output.transactions.map(t=><div className="live-item" key={t.id}><span>#{t.id} · Score {t.risk_score}</span><span className={`badge ${t.risk_level.toLowerCase()}`}>{t.decision}</span></div>)}</div>}</>
}

export default function App(){
  const [user,setUser]=useState(()=>{try{return JSON.parse(localStorage.getItem('user'))}catch{return null}})
  useEffect(()=>{if(user)localStorage.setItem('user',JSON.stringify(user));else localStorage.removeItem('user')},[user])
  const logout=()=>{localStorage.removeItem('token');localStorage.removeItem('user');setUser(null)}
  return <div className="shell"><Nav user={user} logout={logout}/><Routes>
    <Route path="/" element={<Shop/>}/><Route path="/auth" element={<Auth setUser={setUser}/>}/><Route path="/cart" element={user?<Cart/>:<Auth setUser={setUser}/>}/><Route path="/orders" element={user?<Orders/>:<Auth setUser={setUser}/>}/>
    <Route path="/admin" element={user?.role==='admin'?<Admin/>:<Auth setUser={setUser}/>}/>
  </Routes></div>
}
