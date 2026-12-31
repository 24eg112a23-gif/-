import json, pytest
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import User, FraudRule, FraudSetting, Transaction, Blocklist, Allowlist, AuditLog
from app.fraud import score_transaction
from app.account_controls import auto_block_customer, customer_is_blocked

engine=create_engine("sqlite:///:memory:",connect_args={"check_same_thread":False})
TestingSession=sessionmaker(bind=engine)

RULES=[
 ("VELOCITY_5M","Velocity",18,'{"threshold":5}',True),
 ("CARD_TESTING","Card testing",28,'{"threshold":4}',True),
 ("DECLINE_BURST","Decline burst",30,'{"threshold":6}',True),
 ("SHARED_CARD","Shared card",25,'{"threshold":3}',True),
 ("COUNTRY_MISMATCH","Country mismatch",18,'{}',True),
 ("DISPOSABLE_EMAIL","Disposable",22,'{}',True),
 ("NEW_ACCOUNT_HIGH_VALUE","New high value",24,'{"threshold":1000}',True),
 ("HIGH_RISK_CATEGORY","High risk",12,'{"threshold":500}',True),
 ("RAPID_CHECKOUT","Rapid",16,'{"threshold_ms":5000}',True),
 ("BLOCKLIST_HIT","Block",100,'{}',True),
 ("ALLOWLIST_TRUST","Trust",-15,'{"offset":15}',True),
]

@pytest.fixture
def db():
    Base.metadata.create_all(engine)
    s=TestingSession()
    for rid,name,w,p,e in RULES:s.add(FraudRule(id=rid,name=name,weight=w,params_json=p,enabled=e))
    for k,v in {"rules_weight":"0.6","ml_weight":"0.4","low_threshold":"30","review_threshold":"60","critical_threshold":"80","auto_block_threshold":"60"}.items():s.add(FraudSetting(key=k,value=v))
    s.commit()
    yield s
    s.close()
    Base.metadata.drop_all(engine)

def user(db,age_days=60,trusted=False,email="customer@example.com"):
    u=User(name="Test Customer",email=email,password_hash="x",role="customer",trusted=trusted,
           created_at=datetime.utcnow()-timedelta(days=age_days))
    db.add(u);db.commit();db.refresh(u);return u

def add_tx(db,user_id,amount=100,ip="10.0.0.1",card="card-a",device="device-a",status="approved",
           billing="US",shipping="US",email="customer@example.com",minutes=1):
    db.add(Transaction(user_id=user_id,amount=amount,card_fingerprint=card,card_last4="4242",
                       card_brand="Visa",ip=ip,device_id=device,billing_country=billing,shipping_country=shipping,
                       ip_country="US",email=email,status=status,created_at=datetime.utcnow()-timedelta(minutes=minutes)))
    db.commit()

def test_normal_order_low_approve(db):
    u=user(db)
    add_tx(db,u.id,100)
    r=score_transaction(db,{"user_id":u.id,"amount":75,"ip":"10.0.0.1","device_id":"device-a",
                            "card_fingerprint":"card-a","billing_country":"US","shipping_country":"US",
                            "email":u.email,"phone":"5551234567","shipping_address":"1 Main St","cart_to_checkout_ms":12000})
    assert r["risk_level"]=="LOW" and r["decision"]=="APPROVE"

def test_velocity(db):
    u=user(db)
    for i in range(5):add_tx(db,u.id,amount=100,minutes=i)
    r=score_transaction(db,{"user_id":u.id,"amount":100,"ip":"10.0.0.1","device_id":"device-a",
                            "card_fingerprint":"card-a","billing_country":"US","shipping_country":"US","email":u.email,
                            "shipping_address":"1 Main St","cart_to_checkout_ms":12000})
    assert r["risk_score"]>=60

def test_card_testing(db):
    u=user(db)
    for i in range(4):add_tx(db,u.id,20,ip="203.0.113.10",card=f"card-{i}")
    r=score_transaction(db,{"user_id":u.id,"amount":20,"ip":"203.0.113.10","device_id":"device-a",
                            "card_fingerprint":"card-new","billing_country":"US","shipping_country":"US","email":u.email,
                            "shipping_address":"1 Main St","cart_to_checkout_ms":12000})
    assert r["risk_level"]=="CRITICAL"

def test_decline_burst(db):
    u=user(db)
    for i in range(6):add_tx(db,u.id,i+1,status="declined",minutes=i)
    r=score_transaction(db,{"user_id":u.id,"amount":900,"ip":"10.0.0.1","device_id":"device-a",
                            "card_fingerprint":"card-a","billing_country":"US","shipping_country":"US","email":u.email,
                            "shipping_address":"1 Main St","cart_to_checkout_ms":12000})
    assert r["risk_level"]=="CRITICAL" and r["decision"]=="DECLINE"

def test_shared_card(db):
    for i in range(3):
        u=user(db,email=f"user{i}@example.com")
        add_tx(db,u.id,100,card="shared-card")
    r=score_transaction(db,{"user_id":1,"amount":100,"ip":"10.0.0.1","device_id":"device-a",
                            "card_fingerprint":"shared-card","billing_country":"US","shipping_country":"US",
                            "email":"user1@example.com","shipping_address":"1 Main St","cart_to_checkout_ms":12000})
    assert r["risk_score"]>=60

def test_new_account_mismatch_disposable(db):
    u=user(db,age_days=0,email="buyer@mailinator.com")
    r=score_transaction(db,{"user_id":u.id,"amount":1500,"ip":"185.220.101.10","device_id":"new-device",
                            "card_fingerprint":"new-card","billing_country":"US","shipping_country":"BR",
                            "email":"buyer@mailinator.com","phone":"5550000000","shipping_address":"2 Other St",
                            "cart_to_checkout_ms":12000})
    assert r["risk_level"]=="CRITICAL"

def test_blocklist(db):
    u=user(db)
    db.add(Blocklist(kind="ip",value="203.0.113.10",reason="Known fraud"));db.commit()
    r=score_transaction(db,{"user_id":u.id,"amount":10,"ip":"203.0.113.10","device_id":"device-a",
                            "card_fingerprint":"card-a","billing_country":"US","shipping_country":"US","email":u.email,
                            "shipping_address":"1 Main St","cart_to_checkout_ms":12000})
    assert r["decision"]=="DECLINE"

def test_allowlist(db):
    u=user(db,trusted=True,email="trusted@example.com")
    db.add(Allowlist(kind="email",value=u.email,reason="VIP"));db.commit()
    r=score_transaction(db,{"user_id":u.id,"amount":300,"ip":"10.0.0.1","device_id":"device-a",
                            "card_fingerprint":"card-a","billing_country":"US","shipping_country":"US","email":u.email,
                            "shipping_address":"1 Main St","cart_to_checkout_ms":12000})
    assert r["decision"]=="APPROVE"

def test_auto_block_threshold_and_idempotency(db):
    u=user(db)
    assert auto_block_customer(db,u.id,59.99,101) is False
    assert customer_is_blocked(db,u.id) is False

    assert auto_block_customer(db,u.id,60,102) is True
    db.commit()
    assert customer_is_blocked(db,u.id) is True
    assert auto_block_customer(db,u.id,95,103) is True
    db.commit()
    assert db.query(Blocklist).filter(Blocklist.kind=="customer",Blocklist.value==str(u.id)).count()==1
    assert db.query(AuditLog).filter(AuditLog.action=="automatic_customer_block").count()==1

def test_customer_block_overrides_allowlist(db):
    u=user(db,email="trusted-blocked@example.com")
    db.add(Allowlist(kind="customer",value=str(u.id),reason="Trusted"))
    db.add(Blocklist(kind="customer",value=str(u.id),reason="High risk"))
    db.commit()
    r=score_transaction(db,{"user_id":u.id,"amount":50,"ip":"10.0.0.1","device_id":"device-a",
                            "card_fingerprint":"card-a","billing_country":"US","shipping_country":"US",
                            "email":u.email,"shipping_address":"1 Main St","cart_to_checkout_ms":12000})
    assert r["risk_score"]==100 and r["decision"]=="DECLINE"
