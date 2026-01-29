from sqlalchemy.orm import DeclarativeBase, Mapped,mapped_column, relationship
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncAttrs
from sqlalchemy import String, Enum, ForeignKey, Text, DateTime, func, select, Integer
import asyncio, enum
from typing import Optional, List
from datetime import datetime

DATABASE_URL = "postgresql+asyncpg://makspg:1234@localhost/messenger"

engine = create_async_engine(url = DATABASE_URL)
async_session_maker = async_sessionmaker(engine, expire_on_commit=False)


class UserRole(enum.Enum):
    CHIEF = "chief"        # Начальник
    EMPLOYEE = "employee"  # Сотрудник


class Base(AsyncAttrs, DeclarativeBase): 
    pass

class Users(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50),unique=True ,index=True)
    
class Dialogs(Base):
    __tablename__ = "dialogs"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    is_group: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

class DialogParticipant(Base):
    __tablename__ = "dialog_participant"

    dialog_id : Mapped[int] = mapped_column(ForeignKey("dialogs.id"),primary_key=True)
    user_id : Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    role: Mapped[str] = mapped_column(default="member")

class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    dialog_id :Mapped[int] = mapped_column(ForeignKey("dialogs.id"), index=True)
    content : Mapped[str] = mapped_column(Text)

    timestamp: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

async def create_table():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    
    # Сразу добавляем тестовых пользователей, чтобы Foreign Key не ругался
    async with async_session_maker() as session:
        user1 = Users( username="ivan")
        user2 = Users( username="petr")
        session.add_all([user1, user2])
        await session.commit()
    print("База создана, пользователи id=1 и id=2 добавлены!")

if __name__ == "__main__":
    asyncio.run(create_table())

class UserService:
    def __init__(self, session):
        self.session = session

    async def create_user(self, username : str) -> Users:
        user = Users(username=username)
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user
    
    async def get_user_by_id(self, user_id : int ) ->  Optional[Users]:
        result = await self.session.execute(
            select(Users).where(Users.id == user_id)
        )
        return result.scalar_one_or_none()
    
    async def get_user_by_username(self, username: str) -> Optional[Users]:
        result = await self.session.execute(
            select(Users).where(Users.username == username)
        )
        return result.scalar_one_or_none()
    
    async def list_users(self) -> List[Users]:
        result = await self.session.execute(select(Users))
        return result.scalars().all()

class DialogService:
    def __init__(self, session):
        self.session = session

    # Создаёт диалог 1-на-1, если его ещё не
    async def create_private_dialog(self, user_id1 : int, user_id2: int) -> Dialogs:
        existing = await self.find_private_dialog_between(user_id1, user_id2)
        if existing:
            return existing
        
        dialog = Dialogs(is_group=False)
        self.session.add(dialog)
        await self.session.flush()
        print(f"After flush → dialog.id = {dialog.id}")

        self.session.add_all([
            DialogParticipant(dialog_id=dialog.id, user_id=user_id1, role="member"),
            DialogParticipant(dialog_id=dialog.id, user_id=user_id2, role="member")
        ])
        await self.session.commit()
        await self.session.refresh(dialog)
        print(f"Dialog {dialog.id} created successfully")
        return dialog
    
    async def create_group_dialog(self, creator_id: int, name : str | None = None) -> Dialogs:
        dialog = Dialogs(is_group=True)
        self.session.add(dialog)
        await self.session.flush()

        self.session.add(DialogParticipant(dialog_id=dialog.id, user_id=creator_id, role="admin"))

        await self.session.commit()
        await self.session.refresh(dialog)
        return dialog

    async def add_participant(self, dialog_id:int, user_id:int, role: str = "member"):
        participant = DialogParticipant(
            dialog_id=dialog_id,
            user_id=user_id,
            role=role
        )
        self.session.add(participant)
        await self.session.commit()
#функция поиска чата между двумя пользователями
    async def find_private_dialog_between(self, user_id1:int, user_id2:int) -> Optional[Dialogs]:
        result = await self.session.execute(
            select(Dialogs)
            .join(DialogParticipant, Dialogs.id == DialogParticipant.dialog_id)
            .where(
                ~Dialogs.is_group,
                DialogParticipant.user_id.in_([user_id1, user_id2])
            )
            .group_by(Dialogs.id)
            .having(func.count(DialogParticipant.user_id)==2,
            func.sum(func.cast(DialogParticipant.user_id == user_id1, Integer)) == 1,
            func.sum(func.cast(DialogParticipant.user_id == user_id2, Integer)) == 1
            )
        )
        
        return result.scalar_one_or_none()

    async def get_participants(self, dialog_id: int) -> list[int]:
        result = await self.session.execute(
            select(DialogParticipant)
            .where(
                DialogParticipant.dialog_id == dialog_id
            )
        )
        return result.scalars().all()
    
    async def get_user_dialogs(self, user_id : int):
        result = await self.session.execute(
            select(DialogParticipant.dialog_id)
            .where(DialogParticipant.user_id == user_id)
        )
        dialogs_ids =  result.scalars()
        dialogs = await self.session.execute(
        select(Dialogs).where(Dialogs.id.in_(dialogs_ids))
    )
        return [{"id": d.id, "is_group": d.is_group, "created_at": d.created_at} for d in dialogs.scalars().all()]
    
    async def user_in_dialog(self, dialog_id: int, user_id: int) -> bool:
        result = await self.session.execute(
            select(DialogParticipant)
            .where(
                DialogParticipant.dialog_id == dialog_id,
                DialogParticipant.user_id == user_id
            )
        )
        return result.scalar_one_or_none() is not None
    
class MessageService:
    def __init__(self, session):
        self.session = session

    async def get_message(self, dialog_id : int, offset: int, limit : int):
        result = await self.session.execute(
            select(Message)
            .where(Message.dialog_id == dialog_id)
            .order_by(Message.timestamp)
            .offset(offset)
            .limit(limit)
        )
        return [{"id":m.id, "sender_id":m.sender_id, "text":m.content, "timestamp":m.timestamp} for m in result.scalars().all()]

    async def create_and_get_time(
            self,
            dialog_id:int,
            sender_id: int,
            content: str
    ) -> tuple[Message, str]:
        msg = Message(
            dialog_id=dialog_id,
            sender_id=sender_id,
            content= content
        )
        self.session.add(msg)

        try:
            await self.session.commit()
            await self.session.refresh(msg)
            return msg, msg.timestamp.isoformat()
        except Exception as e:
            await self.session.rollback()
            raise