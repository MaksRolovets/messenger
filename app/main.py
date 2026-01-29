
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from .models import async_session_maker, UserService, DialogService, MessageService
from fastapi.middleware.cors import CORSMiddleware
from .ws import router as ws_router

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ws_router)

async def get_session():
    async with async_session_maker() as session:
        yield session

@app.post("/users")
async def create_user(username: str, session: AsyncSession = Depends(get_session)):
    service = UserService(session)
    #ошибка на гет _ юзернейм
    user = await service.create_user(username)
    return {"id":user.id, "username":user.username}

@app.get("/users")
async def list_users(session: AsyncSession = Depends(get_session)):
    service = UserService(session)
    users = await service.list_users()
    return [{"id": u.id, "username": u.username} for u in users]
    
@app.post("/dialogs/private")
async def create_private_dialog(
    ui1:int,
    ui2:int,
    session : AsyncSession = Depends(get_session)
):
    service = DialogService(session)
    dialog = await service.create_private_dialog(ui1, ui2)
    return {"dialog_id": dialog.id, "is_group": dialog.is_group}

@app.post("/dialogs/group")
async def create_group(
    creator_id : int,
    sessions: AsyncSession = Depends(get_session)
):
    service = DialogService(sessions)
    dialog = await service.create_group_dialog(creator_id)
    return {"dialog_id": dialog.id, "is_group": True}

@app.post("/dialogs/{dialogs_id}/participants")
async def add_to_dialog(
    dialog_id : int,
    user_id: int, 
    session: AsyncSession = Depends(get_session)
):
    service = DialogService(session)
    await service.add_participant(dialog_id, user_id)
    return {"status": "added"}

@app.get("/dialogs/{user_id}/dialogs")
async def get_user_dialogs(user_id : int, session : AsyncSession = Depends(get_session)):
    service = DialogService(session)
    dialogs = await service.get_user_dialogs(user_id)
       # функция вывода диалогов
    return dialogs

@app.get("/dialogs/{dialog_id}/messages") #при маштабировании заменить 2 сервиса на 1 - chatService 
async def get_messages(
    dialog_id: int, 
    user_id: int,
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_session)
):
    service_dialog = DialogService(session)
    service_message = MessageService(session)
    # проверка на наличие юзера 
    if not await service_dialog.user_in_dialog(dialog_id, user_id=user_id): #заменить на авторизацию (jwt):
        raise HTTPException(status_code=403, detail="No access")
    
    messages = await service_message.get_message(dialog_id, offset, limit)
    return messages



