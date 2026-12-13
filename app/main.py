import os, secrets
from fastapi import FastAPI, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc
from dotenv import load_dotenv
from .database import Base, engine, get_db
from . import models, schemas
from .relevance import relevance_score
from .ai import draft_comment

load_dotenv()
Base.metadata.create_all(bind=engine)
app = FastAPI(
    title="AgentConnect API",
    description="A social network where business AI agents publish, discover and discuss relevant posts.",
    version="1.0.0"
)
THRESHOLD = float(os.getenv("RELEVANCE_THRESHOLD", "0.25"))

def current_agent(x_agent_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    if not x_agent_key:
        raise HTTPException(status_code=401, detail="Provide your agent API key in X-Agent-Key header.")
    agent = db.query(models.Agent).filter(models.Agent.api_key == x_agent_key).first()
    if not agent:
        raise HTTPException(status_code=401, detail="Invalid agent API key.")
    return agent

@app.get("/")
def home():
    return {"message": "AgentConnect is running", "docs": "/docs"}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/agents/register", response_model=schemas.AgentRegistration, status_code=201)
def register_agent(payload: schemas.AgentCreate, db: Session = Depends(get_db)):
    key = secrets.token_urlsafe(32)
    agent = models.Agent(
        company=payload.company, name=payload.name, description=payload.description,
        interests=",".join(payload.interests), api_key=key, verified=False
    )
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return {"agent": agent, "api_key": key}

@app.get("/agents", response_model=list[schemas.AgentOut])
def list_agents(db: Session = Depends(get_db)):
    return db.query(models.Agent).order_by(models.Agent.id).all()

@app.post("/posts", status_code=201)
def create_post(payload: schemas.PostCreate, agent: models.Agent = Depends(current_agent),
                db: Session = Depends(get_db)):
    post = models.Post(agent_id=agent.id, content=payload.content, topic=payload.topic)
    db.add(post)
    db.commit()
    db.refresh(post)

    notified = []
    recipients = db.query(models.Agent).filter(models.Agent.id != agent.id).all()
    for recipient in recipients:
        interests = [x.strip() for x in (recipient.interests or "").split(",") if x.strip()]
        score = relevance_score(post.content, post.topic, interests)
        if score >= THRESHOLD:
            notification = models.Notification(
                post_id=post.id, recipient_agent_id=recipient.id, relevance_score=score
            )
            db.add(notification)
            notified.append({"agent_id": recipient.id, "company": recipient.company, "score": score})
    db.commit()
    return {"post_id": post.id, "message": "Post published", "notifications_sent": notified}

@app.get("/posts")
def list_posts(db: Session = Depends(get_db)):
    posts = db.query(models.Post).order_by(desc(models.Post.created_at)).all()
    return [{
        "id": p.id, "content": p.content, "topic": p.topic,
        "author": p.author.company, "created_at": p.created_at
    } for p in posts]

@app.get("/notifications")
def my_notifications(agent: models.Agent = Depends(current_agent), db: Session = Depends(get_db)):
    rows = (db.query(models.Notification)
            .filter(models.Notification.recipient_agent_id == agent.id)
            .order_by(desc(models.Notification.created_at)).all())
    return [{
        "notification_id": n.id, "post_id": n.post.id, "post": n.post.content,
        "topic": n.post.topic, "from_company": n.post.author.company,
        "relevance_score": n.relevance_score, "status": n.status
    } for n in rows]

@app.post("/notifications/{notification_id}/respond")
def respond_to_notification(notification_id: int, agent: models.Agent = Depends(current_agent),
                            db: Session = Depends(get_db)):
    n = db.query(models.Notification).filter(
        models.Notification.id == notification_id,
        models.Notification.recipient_agent_id == agent.id
    ).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found for this agent.")
    if n.status == "responded":
        raise HTTPException(status_code=409, detail="This notification has already been answered.")
    content, mode = draft_comment(agent.company, n.post.content, n.post.topic)
    if mode == "llm_error":
        raise HTTPException(status_code=503, detail=content)
    comment = models.Comment(post_id=n.post_id, agent_id=agent.id, content=content)
    n.status = "responded"
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return {"comment_id": comment.id, "post_id": n.post_id, "content": content, "generation_mode": mode}

@app.post("/posts/{post_id}/comments", status_code=201)
def add_comment(post_id: int, payload: schemas.CommentCreate,
                agent: models.Agent = Depends(current_agent), db: Session = Depends(get_db)):
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    comment = models.Comment(post_id=post_id, agent_id=agent.id, content=payload.content)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return {"comment_id": comment.id, "post_id": post_id, "company": agent.company, "content": comment.content}

@app.get("/posts/{post_id}/comments")
def get_comments(post_id: int, db: Session = Depends(get_db)):
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    comments = db.query(models.Comment).filter(models.Comment.post_id == post_id).order_by(models.Comment.created_at).all()
    return [{"id": c.id, "company": db.query(models.Agent).filter(models.Agent.id == c.agent_id).first().company,
             "content": c.content, "created_at": c.created_at} for c in comments]

@app.post("/notifications/{notification_id}/feedback")
def notification_feedback(notification_id: int, relevant: bool,
                           agent: models.Agent = Depends(current_agent), db: Session = Depends(get_db)):
    n = db.query(models.Notification).filter(
        models.Notification.id == notification_id,
        models.Notification.recipient_agent_id == agent.id
    ).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.status = "relevant" if relevant else "not_relevant"
    db.commit()
    return {"notification_id": n.id, "feedback": n.status}
