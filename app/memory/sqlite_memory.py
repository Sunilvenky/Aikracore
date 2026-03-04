"""SQLite Memory Implementation"""
import json
import logging
from typing import List,Dict,Optional
from datetime import datetime
from sqlalchemy import Column,String,Text,DateTime,Integer,create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.config import settings

logger=logging.getLogger(__name__)
Base=declarative_base()

class ConversationModel(Base):
    __tablename__="conversations"
    id=Column(Integer,primary_key=True,autoincrement=True)
    tenant_id=Column(String(255),nullable=True,index=True)
    user_id=Column(String(255),nullable=False,index=True)
    session_id=Column(String(255),nullable=True)
    role=Column(String(50),nullable=False)
    content=Column(Text,nullable=False)
    metadata_json=Column(Text,nullable=True)
    created_at=Column(DateTime,default=datetime.utcnow)

class SQLiteMemory:
    """SQLite-based conversation memory"""
    
    def __init__(self,db_url:Optional[str]=None):
        self.db_url=db_url or settings.database_url
        self.engine=create_engine(self.db_url,connect_args={"check_same_thread":False})
        Base.metadata.create_all(self.engine)
        self.Session=sessionmaker(bind=self.engine)
        logger.info("SQLite memory initialized")
    
    def get_history(self,user_id:str,tenant_id:Optional[str]=None,session_id:Optional[str]=None,limit:int=20)->List[Dict]:
        """Get conversation history"""
        session=self.Session()
        try:
            query=session.query(ConversationModel).filter(ConversationModel.user_id==user_id)
            if tenant_id:
                query=query.filter(ConversationModel.tenant_id==tenant_id)
            if session_id:
                query=query.filter(ConversationModel.session_id==session_id)
            messages=query.order_by(ConversationModel.created_at.desc()).limit(limit).all()
            result=[]
            for msg in reversed(messages):
                data={"role":msg.role,"content":msg.content,"timestamp":msg.created_at.isoformat() if msg.created_at else None}
                if msg.metadata_json:
                    data["metadata"]=json.loads(msg.metadata_json)
                result.append(data)
            return result
        finally:
            session.close()
    
    def save_message(self,user_id:str,role:str,content:str,tenant_id:Optional[str]=None,session_id:Optional[str]=None,metadata:Optional[Dict]=None):
        """Save a message"""
        session=self.Session()
        try:
            msg=ConversationModel(user_id=user_id,tenant_id=tenant_id,session_id=session_id,role=role,content=content,metadata_json=json.dumps(metadata) if metadata else None)
            session.add(msg)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Error saving message: {e}")
        finally:
            session.close()