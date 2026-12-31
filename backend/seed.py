import os, sys, random, hashlib
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(__file__))
from app.database import Base, engine, SessionLocal
from app.models import *
from passlib.context import CryptContext

Base.metadata.create_all(bind=engine)
db=SessionLocal()
pwd=CryptContext(schemes=["bcrypt"],deprecated="auto")
if db.query(User).count()==0:
    db.add(User(name="SafePay Admin",email="admin@safepay.com",password_hash=pwd.hash("Admin@123"),role="admin"))
    customers=[
        ("Alex Morgan","alex@example.com"),("Jordan Lee","jordan@example.com"),
        ("Taylor Kim","taylor@example.com"),("Morgan Diaz","morgan@example.com"),("Casey Smith","casey@example.com")
    ]
    for i,(name,email) in enumerate(customers):
        u=User(name=name,email=email,phone=f"555010{i:04d}",password_hash=pwd.hash("Customer@123"),
               role="customer",trusted=(i==0),created_at=datetime.utcnow()-timedelta(days=30+i*60))
        db.add(u);db.flush();db.add(Cart(user_id=u.id))

categories=["electronics","apparel","home","books","gift_cards","sports","beauty"]
products=[
 ("Nova Headphones","Wireless noise-cancelling headphones",149.99,"electronics"),
 ("Quantum Laptop","14-inch performance laptop",1299.00,"electronics"),
 ("Trail Running Shoes","Lightweight everyday runners",89.50,"sports"),
 ("Ceramic Coffee Set","Handmade ceramic mugs",48.00,"home"),
 ("Classic Watch","Minimal stainless steel watch",199.00,"apparel"),
 ("Wireless Keyboard","Compact mechanical keyboard",79.99,"electronics"),
 ("Canvas Backpack","Water-resistant daily backpack",64.00,"apparel"),
 ("Smart Speaker","Voice assistant smart speaker",119.00,"electronics"),
 ("Gift Card - ₹50","Digital gift card",50.00,"gift_cards"),
 ("Desk Lamp","Adjustable LED desk lamp",39.99,"home"),
 ("Mystery Novel","Bestselling fiction hardcover",24.99,"books"),
 ("Yoga Mat","Extra-thick non-slip mat",34.50,"sports"),
 ("Coffee Grinder","Precision burr grinder",69.00,"home"),
 ("Bluetooth Speaker","Portable waterproof speaker",55.00,"electronics"),
 ("Winter Jacket","Insulated weatherproof jacket",129.00,"apparel"),
 ("Skincare Set","Daily skincare essentials",72.00,"beauty"),
 ("Board Game","Strategy game for 2-4 players",44.00,"home"),
 ("Gym Bottle","Insulated 32oz bottle",28.00,"sports"),
 ("Mechanical Mouse","Ergonomic gaming mouse",59.99,"electronics"),
 ("Amazon Gift Card","Digital gift card",100.00,"gift_cards"),
 ("Cookware Pan","Professional non-stick pan",84.00,"home"),
 ("Bluetooth Earbuds","True wireless earbuds",89.00,"electronics"),
 ("Running Shorts","Quick-dry running shorts",32.00,"sports"),
 ("Leather Wallet","Slim RFID wallet",45.00,"apparel"),
]
for name,desc,price,cat in products:
    db.add(Product(name=name,description=desc,price=price,category=cat,stock=random.randint(10,200),
                   image_url=f"https://picsum.photos/seed/{name.replace(' ','-')}/600/400"))

rules=[
 ("VELOCITY_5M","High transaction velocity",18,"{\"threshold\":5}",True),
 ("CARD_TESTING","Multiple cards in short window",28,"{\"threshold\":4}",True),
 ("DECLINE_BURST","Many failed attempts",30,"{\"threshold\":6}",True),
 ("SHARED_CARD","Card used across accounts",25,"{\"threshold\":3}",True),
 ("COUNTRY_MISMATCH","Country mismatch",18,"{}",True),
 ("DISPOSABLE_EMAIL","Disposable email",22,"{}",True),
 ("NEW_ACCOUNT_HIGH_VALUE","New account high value",24,"{\"threshold\":1000}",True),
 ("HIGH_RISK_CATEGORY","High-risk category",12,"{\"threshold\":500}",True),
 ("RAPID_CHECKOUT","Rapid cart to checkout",16,"{\"threshold_ms\":5000}",True),
 ("BLOCKLIST_HIT","Blocklist match",100,"{}",True),
 ("ALLOWLIST_TRUST","Trusted allowlist match",-15,"{\"offset\":15}",True),
]
for rid,name,weight,params,enabled in rules:
    if not db.query(FraudRule).filter(FraudRule.id==rid).first():
        db.add(FraudRule(id=rid,name=name,weight=weight,params_json=params,enabled=enabled))
settings={"rules_weight":"0.6","ml_weight":"0.4","low_threshold":"30","review_threshold":"60","critical_threshold":"80","auto_block_threshold":"60"}
for k,v in settings.items():
    if not db.query(FraudSetting).filter(FraudSetting.key==k).first(): db.add(FraudSetting(key=k,value=v))
db.commit()

customers=db.query(User).filter(User.role=="customer").all()
if db.query(Transaction).count()<2000:
    existing=db.query(Transaction).count()
    for i in range(existing,2000):
        u=random.choice(customers)
        fraud=random.random()<0.18
        age_hours=random.randint(1,4000)
        created=datetime.utcnow()-timedelta(days=random.randint(0,45),minutes=random.randint(0,1440))
        if fraud:
            amount=random.choice([random.uniform(900,2200),random.uniform(1,5),random.uniform(300,800)])
            ip=random.choice(["203.0.113.10","185.220.101.10","198.51.100.20"])
            risk=random.uniform(62,98);decision="DECLINE" if risk>=80 else "REVIEW";level="CRITICAL" if risk>=80 else "HIGH"
            b,c=random.choice([("US","GB"),("US","DE"),("US","BR")])
        else:
            amount=random.uniform(20,400)
            ip=random.choice(["10.0.0.1","192.168.1.1"])
            risk=random.uniform(3,28);decision="APPROVE";level="LOW";b=c="US"
        card=hashlib.sha256(f"seed-card-{i%80}".encode()).hexdigest()
        tx=Transaction(user_id=u.id,amount=round(amount,2),card_fingerprint=card,card_last4=str(4242+i%1000)[-4:],
                       card_brand="Visa",ip=ip,device_id=f"device-{i%100}",billing_country=b,shipping_country=c,
                       ip_country=random.choice(["US","GB","DE"]),email=u.email,status="declined" if decision=="DECLINE" else "approved",
                       risk_score=round(risk,2),rules_score=round(risk*0.65,2),ml_score=round(risk/100*0.9,3),
                       risk_level=level,decision=decision,latency_ms=random.uniform(18,170),created_at=created)
        db.add(tx)
        if i%100==0: db.flush()
db.commit()
print("Seed complete: 24 products, 5 customers, 2000 transactions")
