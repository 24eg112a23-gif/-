import json
from datetime import datetime
from sqlalchemy.orm import Session
from .models import AuditLog, Blocklist, FraudSetting

def customer_is_blocked(db: Session, user_id: int) -> bool:
    now = datetime.utcnow()
    return db.query(Blocklist.id).filter(
        Blocklist.kind == "customer",
        Blocklist.value == str(user_id),
        ((Blocklist.expires_at.is_(None)) | (Blocklist.expires_at > now))
    ).first() is not None

def auto_block_customer(db: Session, user_id: int, risk_score: float, transaction_id: int) -> bool:
    setting = db.query(FraudSetting).filter(FraudSetting.key == "auto_block_threshold").first()
    threshold = float(setting.value) if setting else 60.0
    if risk_score < threshold:
        return False

    now = datetime.utcnow()
    row = db.query(Blocklist).filter(
        Blocklist.kind == "customer",
        Blocklist.value == str(user_id)
    ).first()
    if row:
        if row.expires_at is not None and row.expires_at <= now:
            row.expires_at = None
            row.reason = f"Automatically blocked after high-risk transaction #{transaction_id} (score {risk_score:.2f})."
        else:
            return True
    else:
        db.add(Blocklist(
            kind="customer",
            value=str(user_id),
            reason=f"Automatically blocked after high-risk transaction #{transaction_id} (score {risk_score:.2f})."
        ))

    db.add(AuditLog(
        user_id=None,
        action="automatic_customer_block",
        target=str(user_id),
        before=None,
        after=json.dumps({"risk_score": risk_score, "transaction_id": transaction_id, "threshold": threshold})
    ))
    return True
