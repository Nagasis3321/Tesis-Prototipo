
from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Index, Integer, String, ForeignKey, Text, UniqueConstraint, func, false
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime, timedelta, timezone

Base = declarative_base()

class Role(Base):
    __tablename__ = "roles"
    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False)

    users = relationship("User", back_populates="role")
    
class OtpCode(Base):
    __tablename__ = "otp_codes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), nullable=False, index=True)
    code = Column(String(50), nullable=False, index=True)
    scope = Column(String(50), nullable=False, index=True) 
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)

    @staticmethod
    def create(email: str, code: str, scope: str):
        return OtpCode(
            email=email,
            code=code,
            scope=scope,
            expires_at=datetime.utcnow() + timedelta(minutes=10)
        )

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    account_name = Column(String(100), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False, default=2)
    is_active = Column(Boolean, nullable=False, server_default=false(), index=True)
    role = relationship("Role", back_populates="users")
    
    def to_dict(self):
        return {
            "id": self.id,
            "email": self.email,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "account_name": self.account_name,
            "role_id": self.role_id,
            "is_active": self.is_active,
        }

    conversations = relationship(
        "Conversation",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    suspensions = relationship(
        "UserSuspension",
        back_populates="user",
        cascade="all, delete-orphan"
    )

class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    last_update_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="conversations")
    messages = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at"
    )

    __table_args__ = (
        Index("ix_conversations_user_updated", "user_id", "last_update_at"),
    )

class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Campos del payload
    message = Column(Text, nullable=False)              
    detected_category = Column(String(100))             
    response = Column(Text)                             

    # Métricas opcionales
    tokens_input = Column(Integer)
    tokens_output = Column(Integer)
    latency_ms = Column(Integer)

    conversation = relationship("Conversation", back_populates="messages")

    __table_args__ = (
        CheckConstraint("tokens_input IS NULL OR tokens_input >= 0", name="ck_tokens_input_nonneg"),
        CheckConstraint("tokens_output IS NULL OR tokens_output >= 0", name="ck_tokens_output_nonneg"),
        CheckConstraint("latency_ms IS NULL OR latency_ms >= 0", name="ck_latency_nonneg"),
        Index("ix_messages_conv_created", "conversation_id", "created_at"),
    )

class Faq(Base):
    __tablename__ = "faqs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)

    category = Column(String(100), nullable=False, index=True)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)

    is_locked = Column(Boolean, nullable=False, server_default=false(), index=True)

    __table_args__ = (
        CheckConstraint("TRIM(category) <> ''", name="ck_faq_category_nonempty"),
        CheckConstraint("TRIM(question) <> ''", name="ck_faq_question_nonempty"),
        CheckConstraint("TRIM(answer) <> ''", name="ck_faq_answer_nonempty"),
        UniqueConstraint("category", "question", name="uq_faq_category_question"),
        Index("ix_faqs_category_created", "category", "created_at"),
        Index("ix_faqs_category_locked", "category", "is_locked"),
    )

class UserSuspension(Base):
    __tablename__ = "user_suspensions"

    id = Column(Integer, primary_key=True, autoincrement=True)

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    blocked_message = Column(Text, nullable=False)
    reason = Column(String(255), nullable=True)
    severity = Column(Integer, nullable=False)
    start_suspension = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    end_suspension = Column(DateTime(timezone=True), nullable=False, index=True)
    early_unsuspension = Column(DateTime(timezone=True), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True),nullable=False,server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="suspensions")

    __table_args__ = (
        CheckConstraint("severity BETWEEN 1 AND 4", name="ck_user_suspensions_severity_range"),
        CheckConstraint("end_suspension >= start_suspension", name="ck_user_suspensions_end_after_start"),
        CheckConstraint("early_unsuspension IS NULL OR early_unsuspension >= start_suspension", name="ck_user_suspensions_early_after_start"),
        Index("ix_user_suspensions_user_period", "user_id", "start_suspension", "end_suspension"),
    )

##-------------------------------------------------------------------------------------

# Script para crear las tablas y los roles por defecto
def create_tables_and_default_roles(engine):

    Base.metadata.create_all(engine)

    from sqlalchemy.orm import sessionmaker

    Session = sessionmaker(bind=engine)
    session = Session()

    if not session.query(Role).filter_by(id=1).first():
        admin_role = Role(id=1, name="admin")
        session.add(admin_role)

    if not session.query(Role).filter_by(id=2).first():
        user_role = Role(id=2, name="user")
        session.add(user_role)
        
    session.commit()
    session.close()