import os, json, hashlib, secrets
from datetime import datetime, timedelta
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr
from sqlalchemy import or_, desc, func
from sqlalchemy.orm import Session
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from .database import Base, engine, get_db
from .models import *
from .fraud import score_transaction, active_list
from .account_controls import auto_block_customer, customer_is_blocked

JWT_SECRET = os.getenv("JWT_SECRET", "change-this-in-production")
JWT_ALGORITHM = "HS256"
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@safepay.com").lower()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer = HTTPBearer()
limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title="SafePay Shop", version="1.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
Base.metadata.create_all(bind=engine)

class ConnectionManager:
    def __init__(self): self.connections: list[WebSocket] = []
    async def connect(self, ws): await ws.accept(); self.connections.append(ws)
    def disconnect(self, ws):
        if ws in self.connections: self.connections.remove(ws)
    async def broadcast(self, message):
        for ws in list(self.connections):
            try: await ws.send_json(message)
            except: self.disconnect(ws)
manager = ConnectionManager()

class RegisterIn(BaseModel):
    name: str
    email: EmailStr
    password: str
    phone: Optional[str] = None
class LoginIn(BaseModel):
    email: EmailStr
    password: str
class CartIn(BaseModel):
    product_id: int
    quantity: int = 1
    action: str = "add"
class CheckoutIn(BaseModel):
    shipping_address: str
    billing_address: str
    email: EmailStr
    phone: Optional[str] = None
    billing_country: str = "US"
    shipping_country: str = "US"
    ip: str = "10.0.0.1"
    device_id: str = "web-device"
    card_number: str
    expiry: str
    cvv: str
    card_name: str
    cart_to_checkout_ms: Optional[int] = None

def create_token(user: User):
    exp = datetime.utcnow() + timedelta(minutes=int(os.getenv("JWT_EXPIRE_MINUTES", "60")))
    return jwt.encode({"sub": str(user.id), "role": user.role, "exp": exp}, JWT_SECRET, algorithm=JWT_ALGORITHM)

def current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user = db.query(User).filter(User.id == int(payload["sub"])).first()
        if not user: raise HTTPException(401, "Invalid token")
        if user.role == "customer" and customer_is_blocked(db, user.id):
            raise HTTPException(403, "Account blocked. Contact support for assistance.")
        if user.role == "admin" and user.email.lower() != ADMIN_EMAIL:
            raise HTTPException(403, "This is not the configured administrator account.")
        return user
    except JWTError:
        raise HTTPException(401, "Invalid or expired token")

def admin_user(user: User = Depends(current_user)):
    if user.role != "admin" or user.email.lower() != ADMIN_EMAIL:
        raise HTTPException(403, "Admin access required")
    return user

def audit(db: Session, user: User, action: str, target: str, before=None, after=None):
    db.add(AuditLog(user_id=user.id, action=action, target=target,
                    before=json.dumps(before, default=str) if before is not None else None,
                    after=json.dumps(after, default=str) if after is not None else None))

@app.post("/api/auth/register")
@limiter.limit("10/minute")
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)):
    if str(payload.email).lower() == ADMIN_EMAIL:
        raise HTTPException(409, "This email is reserved for the administrator.")
    if db.query(User).filter(User.email == str(payload.email).lower()).first():
        raise HTTPException(409, "Email already registered")
    user = User(name=payload.name, email=str(payload.email).lower(), phone=payload.phone,
                password_hash=pwd_context.hash(payload.password), role="customer")
    db.add(user); db.commit(); db.refresh(user)
    db.add(Cart(user_id=user.id)); db.commit()
    return {"access_token": create_token(user), "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role}}

@app.post("/api/auth/login")
@limiter.limit("5/minute")
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == str(payload.email).lower()).first()
    if not user or not pwd_context.verify(payload.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    if user.role == "admin" and user.email.lower() != ADMIN_EMAIL:
        raise HTTPException(403, "This is not the configured administrator account.")
    if user.role == "customer" and customer_is_blocked(db, user.id):
        raise HTTPException(403, "Account blocked. Contact support for assistance.")
    return {"access_token": create_token(user), "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role}}

@app.get("/api/products")
def products(search: str = "", category: str = "", db: Session = Depends(get_db)):
    q = db.query(Product)
    if search: q = q.filter(or_(Product.name.ilike(f"%{search}%"), Product.description.ilike(f"%{search}%")))
    if category: q = q.filter(Product.category == category)
    return [{"id": p.id, "name": p.name, "description": p.description, "price": p.price,
             "category": p.category, "stock": p.stock, "image_url": p.image_url} for p in q.all()]

@app.get("/api/cart")
def get_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    cart = db.query(Cart).filter(Cart.user_id == user.id).first()
    items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all() if cart else []
    out=[]
    for i in items:
        p=db.query(Product).filter(Product.id==i.product_id).first()
        if p: out.append({"product": {"id":p.id,"name":p.name,"price":p.price,"image_url":p.image_url,"category":p.category}, "quantity":i.quantity})
    return out

@app.post("/api/cart")
def update_cart(payload: CartIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    cart = db.query(Cart).filter(Cart.user_id == user.id).first()
    if not cart:
        cart=Cart(user_id=user.id); db.add(cart); db.commit(); db.refresh(cart)
    item=db.query(CartItem).filter(CartItem.cart_id==cart.id, CartItem.product_id==payload.product_id).first()
    if payload.action=="remove":
        if item: db.delete(item)
    else:
        if item: item.quantity=max(1,payload.quantity)
        else: db.add(CartItem(cart_id=cart.id,product_id=payload.product_id,quantity=max(1,payload.quantity)))
    db.commit()
    return {"ok":True}

@app.get("/api/orders")
def orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    out=[]
    for o in db.query(Order).filter(Order.user_id==user.id).order_by(desc(Order.created_at)).all():
        tx=db.query(Transaction).filter(Transaction.order_id==o.id).first()
        out.append({"id":o.id,"amount":o.amount,"status":o.status,"created_at":o.created_at.isoformat(),
                    "decision":tx.decision if tx else o.status})
    return out

def card_brand(number: str):
    n=number.replace(" ","")
    if n.startswith("4"): return "Visa"
    if n.startswith("5"): return "Mastercard"
    if n.startswith("3"): return "Amex"
    return "Unknown"

@app.post("/api/checkout")
@limiter.limit("20/minute")
async def checkout(payload: CheckoutIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    cart=db.query(Cart).filter(Cart.user_id==user.id).first()
    items=db.query(CartItem).filter(CartItem.cart_id==cart.id).all() if cart else []
    if not items: raise HTTPException(400,"Cart is empty")
    amount=0.0
    categories=[]
    for i in items:
        p=db.query(Product).filter(Product.id==i.product_id).first()
        if not p or p.stock < i.quantity: raise HTTPException(400,f"Insufficient stock: {p.name if p else 'product'}")
        amount += p.price*i.quantity
        categories.append(p.category)
    n=payload.card_number.replace(" ","")
    if not n.isdigit() or len(n)<12: raise HTTPException(400,"Invalid card number")
    fingerprint=hashlib.sha256((n+JWT_SECRET).encode()).hexdigest()
    score_payload={"user_id":user.id,"amount":amount,"ip":payload.ip,"device_id":payload.device_id,
                   "card_fingerprint":fingerprint,"billing_country":payload.billing_country,
                   "shipping_country":payload.shipping_country,"email":str(payload.email),
                   "phone":payload.phone,"shipping_address":payload.shipping_address,
                   "cart_to_checkout_ms":payload.cart_to_checkout_ms,"categories":categories}
    result=score_transaction(db,score_payload)
    order=Order(user_id=user.id,amount=amount,shipping_address=payload.shipping_address,status="pending")
    db.add(order); db.commit(); db.refresh(order)
    for i in items:
        p=db.query(Product).filter(Product.id==i.product_id).first()
        db.add(OrderItem(order_id=order.id,product_id=i.product_id,quantity=i.quantity,price=p.price))
        p.stock-=i.quantity
        db.delete(i)
    clean_n=n
    payment_declined=clean_n=="4000000000000002"
    status="declined" if payment_declined else ("review" if result["decision"]=="REVIEW" else "approved")
    if result["decision"]=="DECLINE" or payment_declined: status="declined"
    tx=Transaction(user_id=user.id,order_id=order.id,amount=amount,card_fingerprint=fingerprint,
                   card_last4=n[-4:],card_brand=card_brand(n),ip=payload.ip,device_id=payload.device_id,
                   billing_country=payload.billing_country,shipping_country=payload.shipping_country,
                   ip_country=result["features"]["ip_country"],email=str(payload.email),phone=payload.phone,
                   shipping_address=payload.shipping_address,status=status,risk_score=result["risk_score"],
                   rules_score=result["rules_score"],ml_score=result["ml_score"],risk_level=result["risk_level"],
                   decision=result["decision"],latency_ms=result["latency_ms"],
                   cart_to_checkout_ms=payload.cart_to_checkout_ms)
    db.add(tx); db.commit(); db.refresh(tx)
    account_blocked = auto_block_customer(db, user.id, tx.risk_score, tx.id)
    for reason in result["reasons"]:
        db.add(FraudRuleResult(transaction_id=tx.id,rule_id=reason["rule_id"],points=reason["points"],detail=reason["description"]))
    if result["decision"]=="REVIEW":
        db.add(ReviewCase(transaction_id=tx.id,notes=""))
    db.commit()
    await manager.broadcast({"type":"transaction","id":tx.id,"amount":amount,"risk_score":tx.risk_score,
                             "risk_level":tx.risk_level,"decision":tx.decision,"account_blocked":account_blocked,
                             "created_at":tx.created_at.isoformat()})
    order.status="declined" if tx.decision=="DECLINE" or payment_declined else ("review" if tx.decision=="REVIEW" else "approved")
    db.commit()
    message=("Your account has been temporarily blocked while we review this payment. Please contact support."
             if account_blocked else
             ("Payment approved." if tx.decision=="APPROVE" else
              ("Additional verification required." if tx.decision=="REVIEW" else "Payment declined.")))
    return {"order_id":order.id,"decision":tx.decision,"risk_score":tx.risk_score,"risk_level":tx.risk_level,
            "account_blocked":account_blocked,"message":message,"fraud":result}

@app.websocket("/ws/transactions")
async def transaction_ws(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@app.get("/api/fraud/transactions")
def fraud_transactions(page: int=1, per_page: int=25, search: str="", decision: str="", risk_level: str="",
                       _admin: User=Depends(admin_user), db: Session=Depends(get_db)):
    q=db.query(Transaction)
    if search:
        like=f"%{search}%"
        q=q.filter(or_(Transaction.ip.ilike(like),Transaction.email.ilike(like),Transaction.card_fingerprint.ilike(like)))
    if decision: q=q.filter(Transaction.decision==decision)
    if risk_level: q=q.filter(Transaction.risk_level==risk_level)
    total=q.count()
    rows=q.order_by(desc(Transaction.created_at)).offset((page-1)*per_page).limit(per_page).all()
    return {"total":total,"items":[tx_json(db,t) for t in rows]}

def tx_json(db: Session,t: Transaction):
    user=db.query(User).filter(User.id==t.user_id).first()
    reasons=[{"rule_id":r.rule_id,"description":r.detail,"points":r.points}
             for r in db.query(FraudRuleResult).filter(FraudRuleResult.transaction_id==t.id).all()]
    return {"id":t.id,"user_id":t.user_id,"user_email":user.email if user else t.email,
            "amount":t.amount,"ip":t.ip,"device_id":t.device_id,"card_fingerprint":t.card_fingerprint,
            "card_last4":t.card_last4,"billing_country":t.billing_country,"shipping_country":t.shipping_country,
            "ip_country":t.ip_country,"risk_score":t.risk_score,"risk_level":t.risk_level,
            "decision":t.decision,"rules_score":t.rules_score,"ml_score":t.ml_score,
            "latency_ms":t.latency_ms,"status":t.status,"created_at":t.created_at.isoformat(),
            "reasons":reasons}

@app.get("/api/fraud/transactions/{tx_id}")
def transaction_detail(tx_id:int,_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    t=db.query(Transaction).filter(Transaction.id==tx_id).first()
    if not t: raise HTTPException(404,"Transaction not found")
    related=db.query(Transaction).filter(or_(Transaction.user_id==t.user_id,Transaction.ip==t.ip,
        Transaction.card_fingerprint==t.card_fingerprint,Transaction.device_id==t.device_id)).order_by(desc(Transaction.created_at)).limit(20).all()
    return {"transaction":tx_json(db,t),"timeline":[tx_json(db,x) for x in related]}

@app.get("/api/fraud/rules")
def list_rules(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    return [{"id":r.id,"name":r.name,"weight":r.weight,"params":json.loads(r.params_json),
             "enabled":r.enabled,"modified_by":r.modified_by,"modified_at":r.modified_at.isoformat()} for r in db.query(FraudRule).all()]

class RuleIn(BaseModel):
    weight: Optional[float]=None
    enabled: Optional[bool]=None
    params: Optional[dict]=None

@app.put("/api/fraud/rules/{rule_id}")
def update_rule(rule_id:str,payload:RuleIn,_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    r=db.query(FraudRule).filter(FraudRule.id==rule_id).first()
    if not r: raise HTTPException(404,"Rule not found")
    before={"weight":r.weight,"enabled":r.enabled,"params":json.loads(r.params_json)}
    if payload.weight is not None: r.weight=payload.weight
    if payload.enabled is not None: r.enabled=payload.enabled
    if payload.params is not None: r.params_json=json.dumps(payload.params)
    r.modified_by=_admin.email;r.modified_at=datetime.utcnow()
    after={"weight":r.weight,"enabled":r.enabled,"params":json.loads(r.params_json)}
    audit(db,_admin,"rule_change",rule_id,before,after);db.commit()
    return {"ok":True}

@app.get("/api/fraud/settings")
def get_settings(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    settings={r.key:r.value for r in db.query(FraudSetting).all()}
    settings.setdefault("auto_block_threshold","60")
    return settings

@app.put("/api/fraud/settings")
def set_settings(payload:dict,_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    before={r.key:r.value for r in db.query(FraudSetting).all()}
    for k,v in payload.items():
        r=db.query(FraudSetting).filter(FraudSetting.key==k).first()
        if r: r.value=str(v)
        else: db.add(FraudSetting(key=k,value=str(v)))
    audit(db,_admin,"settings_change","fraud_settings",before,payload);db.commit()
    return {"ok":True}

@app.post("/api/fraud/rules/simulate")
def simulate_rules(payload:dict,_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    since=datetime.utcnow()-timedelta(days=7)
    txs=db.query(Transaction).filter(Transaction.created_at>=since).all()
    # What-if estimate: apply weight/threshold payload as a single blended parameter without mutating data.
    flips=0
    weight=float(payload.get("weight",1.0))
    threshold=float(payload.get("threshold",60))
    for t in txs:
        what_if=min(100,t.risk_score*weight)
        old=t.decision
        new="APPROVE" if what_if<threshold else ("REVIEW" if what_if<80 else "DECLINE")
        if old!=new: flips+=1
    return {"transactions":len(txs),"estimated_decision_flips":flips}

@app.post("/api/fraud/model/retrain")
def retrain(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    import subprocess,sys
    script=os.path.join(os.path.dirname(__file__),"..","seed.py")
    train=os.path.join(os.path.dirname(__file__),"..","..","ml","train_model.py")
    result=subprocess.run([sys.executable,train],cwd=os.path.dirname(__file__),capture_output=True,text=True)
    if result.returncode!=0: raise HTTPException(500,result.stderr)
    audit(db,_admin,"model_retrain","fraud_model",None,None);db.commit()
    return {"ok":True,"metrics":json.loads(result.stdout.strip().splitlines()[-1]) if result.stdout else {"status":"trained"}}

class ScoreIn(BaseModel):
    user_id: Optional[int]=None
    amount: float
    ip: str="10.0.0.1"
    device_id: str="web-device"
    card_fingerprint: Optional[str]=None
    billing_country: str="US"
    shipping_country: str="US"
    email: str=""
    phone: Optional[str]=None
    shipping_address: str=""
    cart_to_checkout_ms: Optional[int]=None
    categories: list[str]=[]

@app.post("/api/fraud/score")
def public_score(payload:ScoreIn,db:Session=Depends(get_db)):
    return score_transaction(db,payload.model_dump())

@app.get("/api/review/queue")
def review_queue(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    cases=db.query(ReviewCase).filter(ReviewCase.resolved_at.is_(None)).all()
    out=[]
    for c in cases:
        t=db.query(Transaction).filter(Transaction.id==c.transaction_id).first()
        if t: out.append({"case_id":c.id,"notes":c.notes,"transaction":tx_json(db,t)})
    return out

class ReviewIn(BaseModel):
    decision: str
    notes: str=""

@app.post("/api/review/{tx_id}/decision")
def review_decision(tx_id:int,payload:ReviewIn,_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    if payload.decision not in {"APPROVE","DECLINE","ESCALATE"}:
        raise HTTPException(400,"Invalid decision")
    t=db.query(Transaction).filter(Transaction.id==tx_id).first()
    if not t: raise HTTPException(404,"Transaction not found")
    before=t.decision
    c=db.query(ReviewCase).filter(ReviewCase.transaction_id==tx_id).first()
    if c:
        c.analyst_id=_admin.id;c.decision=payload.decision;c.notes=payload.notes;c.resolved_at=datetime.utcnow()
    else:
        db.add(ReviewCase(transaction_id=tx_id,analyst_id=_admin.id,decision=payload.decision,notes=payload.notes,resolved_at=datetime.utcnow()))
    t.decision="APPROVE" if payload.decision=="APPROVE" else ("DECLINE" if payload.decision=="DECLINE" else "REVIEW")
    audit(db,_admin,"manual_decision",str(tx_id),{"decision":before},{"decision":payload.decision,"notes":payload.notes})
    db.commit()
    return {"ok":True}

class ListIn(BaseModel):
    kind: str
    value: str
    reason: str=""
    expires_at: Optional[datetime]=None

@app.get("/api/blocklist")
def get_blocklist(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    return [{"id":x.id,"kind":x.kind,"value":x.value,"reason":x.reason,
             "expires_at":x.expires_at.isoformat() if x.expires_at else None} for x in db.query(Blocklist).all()]

@app.post("/api/blocklist")
def add_blocklist(payload:ListIn,_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    if db.query(Blocklist).filter(Blocklist.kind==payload.kind,Blocklist.value==payload.value).first(): return {"ok":True}
    db.add(Blocklist(kind=payload.kind,value=payload.value,reason=payload.reason,expires_at=payload.expires_at))
    audit(db,_admin,"blocklist_add",payload.kind,{},payload.model_dump(mode="json"));db.commit()
    return {"ok":True}

@app.delete("/api/blocklist/{item_id}")
def delete_blocklist(item_id:int,_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    x=db.query(Blocklist).filter(Blocklist.id==item_id).first()
    if not x: raise HTTPException(404,"Not found")
    audit(db,_admin,"blocklist_remove",str(item_id),{"kind":x.kind,"value":x.value},{});db.delete(x);db.commit()
    return {"ok":True}

@app.get("/api/allowlist")
def get_allowlist(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    return [{"id":x.id,"kind":x.kind,"value":x.value,"reason":x.reason,
             "expires_at":x.expires_at.isoformat() if x.expires_at else None} for x in db.query(Allowlist).all()]

@app.post("/api/allowlist")
def add_allowlist(payload:ListIn,_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    db.add(Allowlist(kind=payload.kind,value=payload.value,reason=payload.reason,expires_at=payload.expires_at))
    audit(db,_admin,"allowlist_add",payload.kind,{},payload.model_dump(mode="json"));db.commit()
    return {"ok":True}

@app.delete("/api/allowlist/{item_id}")
def delete_allowlist(item_id:int,_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    x=db.query(Allowlist).filter(Allowlist.id==item_id).first()
    if not x: raise HTTPException(404,"Not found")
    audit(db,_admin,"allowlist_remove",str(item_id),{"kind":x.kind,"value":x.value},{});db.delete(x);db.commit()
    return {"ok":True}

@app.get("/api/stats/overview")
def stats_overview(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    today=datetime.utcnow().replace(hour=0,minute=0,second=0,microsecond=0)
    txs=db.query(Transaction).filter(Transaction.created_at>=today).all()
    total=len(txs)
    approve=sum(1 for t in txs if t.decision=="APPROVE")
    decline=sum(1 for t in txs if t.decision=="DECLINE")
    review=sum(1 for t in txs if t.decision=="REVIEW")
    blocked=sum(t.amount for t in txs if t.decision=="DECLINE")
    active_customer_blocks=db.query(Blocklist).filter(Blocklist.kind=="customer",
        or_(Blocklist.expires_at.is_(None),Blocklist.expires_at>datetime.utcnow())).count()
    return {"total":total,"approval_rate":round(approve/total*100,1) if total else 0,
            "decline_rate":round(decline/total*100,1) if total else 0,"review":review,
            "fraud_amount_blocked":round(blocked,2),
            "blocked_customers":active_customer_blocks,
            "average_risk":round(sum(t.risk_score for t in txs)/total,2) if total else 0,
            "average_latency":round(sum(t.latency_ms for t in txs)/total,2) if total else 0}

@app.get("/api/stats/timeseries")
def stats_timeseries(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    since=datetime.utcnow()-timedelta(days=7)
    txs=db.query(Transaction).filter(Transaction.created_at>=since).all()
    buckets={}
    for t in txs:
        hour=t.created_at.strftime("%Y-%m-%d %H:00")
        b=buckets.setdefault(hour,{"time":hour,"approved":0,"review":0,"declined":0})
        if t.decision=="APPROVE":b["approved"]+=1
        elif t.decision=="REVIEW":b["review"]+=1
        else:b["declined"]+=1
    return sorted(buckets.values(),key=lambda x:x["time"])

@app.get("/api/stats/rules")
def stats_rules(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    rows=db.query(FraudRuleResult.rule_id,func.count(FraudRuleResult.id)).group_by(FraudRuleResult.rule_id).all()
    return [{"rule":r,"count":c} for r,c in rows]

@app.get("/api/stats/model")
def stats_model(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    path=os.path.join(os.path.dirname(__file__),"..","..","ml","model_metrics.json")
    if os.path.exists(path):
        with open(path) as f:return json.load(f)
    return {"precision":0,"recall":0,"f1":0,"roc_auc":0,"confusion_matrix":[[0,0],[0,0]],
            "false_positive_rate":0,"feature_importance":[]}

@app.get("/api/customers")
def customers(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    users=db.query(User).filter(User.role=="customer").all()
    out=[]
    now=datetime.utcnow()
    for u in users:
        txs=db.query(Transaction).filter(Transaction.user_id==u.id).all()
        block=db.query(Blocklist).filter(Blocklist.kind=="customer",Blocklist.value==str(u.id),
            or_(Blocklist.expires_at.is_(None),Blocklist.expires_at>now)).first()
        out.append({"id":u.id,"name":u.name,"email":u.email,"account_age_hours":round((now-u.created_at).total_seconds()/3600,1),
                    "total_orders":len(txs),"lifetime_value":round(sum(t.amount for t in txs),2),
                    "average_risk":round(sum(t.risk_score for t in txs)/len(txs),2) if txs else 0,
                    "previous_flags":sum(1 for t in txs if t.risk_level in {"HIGH","CRITICAL"}),
                    "blocked":block is not None,"blocklist_id":block.id if block else None})
    return out

@app.get("/api/customers/{user_id}")
def customer_detail(user_id:int,_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    u=db.query(User).filter(User.id==user_id).first()
    if not u: raise HTTPException(404,"Customer not found")
    txs=db.query(Transaction).filter(Transaction.user_id==user_id).all()
    return {"id":u.id,"name":u.name,"email":u.email,"trusted":u.trusted,
            "total_orders":len(txs),"lifetime_value":sum(t.amount for t in txs),
            "average_risk":sum(t.risk_score for t in txs)/len(txs) if txs else 0,
            "shared_cards":db.query(func.count(func.distinct(Transaction.card_fingerprint))).filter(Transaction.user_id==user_id).scalar() or 0,
            "shared_ips":db.query(func.count(func.distinct(Transaction.ip))).filter(Transaction.user_id==user_id).scalar() or 0,
            "shared_devices":db.query(func.count(func.distinct(Transaction.device_id))).filter(Transaction.user_id==user_id).scalar() or 0}

@app.get("/api/alerts")
def alerts(db:Session=Depends(get_db)):
    rows=db.query(Alert).order_by(desc(Alert.created_at)).limit(50).all()
    out=[{"id":x.id,"title":x.title,"message":x.message,"severity":x.severity,"created_at":x.created_at.isoformat()} for x in rows]
    today=datetime.utcnow()-timedelta(minutes=15)
    txs=db.query(Transaction).filter(Transaction.created_at>=today).all()
    if txs:
        decline=sum(1 for t in txs if t.decision=="DECLINE")/len(txs)
        if decline>.30:
            out.insert(0,{"id":"live","title":"High decline rate","message":f"Decline rate is {decline*100:.1f}% in the last 15 minutes","severity":"critical","created_at":datetime.utcnow().isoformat()})
    return out

@app.get("/api/audit")
def audit_logs(_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    rows=db.query(AuditLog).order_by(desc(AuditLog.created_at)).limit(200).all()
    return [{"id":r.id,"user_id":r.user_id,"action":r.action,"target":r.target,"before":r.before,
             "after":r.after,"created_at":r.created_at.isoformat()} for r in rows]

def save_simulated_transaction(db:Session,user_id:int,payload:dict,result:dict):
    tx=Transaction(user_id=user_id,amount=payload["amount"],card_fingerprint=payload["card_fingerprint"],
        card_last4=payload["card_fingerprint"][-4:],card_brand="Visa",ip=payload["ip"],device_id=payload["device_id"],
        user_agent="FraudAttackSimulator/1.0",billing_country=payload["billing_country"],
        shipping_country=payload["shipping_country"],ip_country=result["features"]["ip_country"],
        email=payload["email"],phone=payload.get("phone"),shipping_address=payload["shipping_address"],
        status="declined" if result["decision"]=="DECLINE" else ("review" if result["decision"]=="REVIEW" else "approved"),
        risk_score=result["risk_score"],rules_score=result["rules_score"],ml_score=result["ml_score"],
        risk_level=result["risk_level"],decision=result["decision"],latency_ms=result["latency_ms"],
        cart_to_checkout_ms=payload.get("cart_to_checkout_ms"))
    db.add(tx);db.commit();db.refresh(tx)
    for reason in result["reasons"]:
        db.add(FraudRuleResult(transaction_id=tx.id,rule_id=reason["rule_id"],points=reason["points"],detail=reason["description"]))
    if result["decision"]=="REVIEW":db.add(ReviewCase(transaction_id=tx.id,notes="Generated by simulator"))
    db.commit()
    return tx

@app.post("/api/fraud/simulate/{scenario}")
async def fraud_simulate(scenario:str,_admin:User=Depends(admin_user),db:Session=Depends(get_db)):
    users=db.query(User).filter(User.role=="customer").all()
    if not users: raise HTTPException(400,"Seed customers first")
    ids=[u.id for u in users]
    generated=[]
    for i in range(8 if scenario!="normal" else 12):
        user_id=ids[i%len(ids)]
        ip="10.0.0.1";device="device-normal";card=hashlib.sha256(f"card-normal-{i}".encode()).hexdigest()
        amount=75.0+i*5;b_country="US";s_country="US";email=users[i%len(users)].email
        cart_ms=12000
        if scenario=="card-testing":
            ip="203.0.113.10"; amount=20.0+i*0.5; card=hashlib.sha256(f"card-test-{i}".encode()).hexdigest()
        elif scenario=="velocity":
            ip="198.51.100.20"; amount=250.0+i*20; device=f"device-velocity-{i%2}"
        elif scenario=="account_takeover" or scenario=="account-takeover":
            ip="185.220.101.10";b_country="US";s_country="BR";email="takeover@mailinator.com";amount=900
            card=hashlib.sha256(f"stolen-shared-card".encode()).hexdigest();device="device-new"
        elif scenario=="stolen-card-burst":
            ip="198.51.100.20";card=hashlib.sha256(b"stolen-burst-card").hexdigest();amount=900+i*100
            b_country="US";s_country="GB";device="device-burst"
        payload={"amount":amount,"ip":ip,"device_id":device,"card_fingerprint":card,
                 "billing_country":b_country,"shipping_country":s_country,"email":email,
                 "phone":"5550000000","shipping_address":f"{100+i} Fraud Demo St","cart_to_checkout_ms":cart_ms,
                 "categories":["electronics"] if scenario!="normal" else ["home"]}
        payload["user_id"]=user_id
        result=score_transaction(db,payload)
        tx=save_simulated_transaction(db,user_id,payload,result)
        generated.append({"id":tx.id,"risk_score":tx.risk_score,"risk_level":tx.risk_level,"decision":tx.decision})
        await manager.broadcast({"type":"transaction","id":tx.id,"amount":tx.amount,"risk_score":tx.risk_score,
                                 "risk_level":tx.risk_level,"decision":tx.decision,"created_at":tx.created_at.isoformat()})
    return {"scenario":scenario,"count":len(generated),"transactions":generated}
