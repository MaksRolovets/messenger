from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from .manager import manager
from .models import DialogService, async_session_maker, MessageService

router = APIRouter()

@router.websocket("/ws/{user_id}")
async def websocket_end(user_id : int ,ws : WebSocket):
    await manager.connect(user_id, ws)
    try:
        while True:
            data = await ws.receive_json()
            
            dialog_id = data["dialog_id"]
            to_text = data["text"]

            if not dialog_id or not to_text:
                await ws.send_json({"error": "Missing dialog_id or text"})
                continue

            async with async_session_maker() as session:
                dialog_service = DialogService(session)
                message_service = MessageService(session)

                if not await dialog_service.user_in_dialog(dialog_id, user_id):
                    await ws.send_json({"error": "No access to this dialog"})
                    continue

                try:
                    _, timestamp_iso = await message_service.create_and_get_time(
                        dialog_id=dialog_id,
                        sender_id=user_id,
                        content=to_text
                    )
                except Exception:
                    await ws.send_json({"type": "error", "message": "Could not save message"})
                    continue



            participants = await dialog_service.get_participants(dialog_id)
            recipient_ids = [p.user_id for p in participants]  # включая отправителя
            if not participants:
                await ws.send_text("dialog not found")
                continue

            message_payload = {
                "type": "message",
                "dialog_id": dialog_id,
                "sender_id": user_id,
                "text": to_text,
                "timestamp": timestamp_iso
            }

            for rid in recipient_ids:
                await manager.send(rid, message_payload)
    except WebSocketDisconnect:      
        manager.disconnect(user_id)
        print("Клиент отключился")
    except Exception as e:
        print(e)