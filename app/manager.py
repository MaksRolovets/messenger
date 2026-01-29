from fastapi import WebSocket, WebSocketDisconnect

class ConnectionManager:
    def __init__(self):
        self.connections: dict[int, WebSocket] = {}

    async def connect(self, user_id:int, ws : WebSocket):
        await ws.accept()
        self.connections[user_id] = ws
        print(f"user {user_id} is online")

    def disconnect(self, user_id : int):
        self.connections.pop(user_id, None)
        print(f"user {user_id} is offline")

    async def send(self, user_id: int, data: dict):
        ws = self.connections.get(user_id)
        if not ws:
            return False

        try:
            await ws.send_json(data)          # ← вот главное изменение!
            return True
        except Exception as e:
            self.disconnect(user_id)          # чистим упавшие соединения
            return False

manager = ConnectionManager()