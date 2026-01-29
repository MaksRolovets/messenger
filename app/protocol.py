
def message_event(dialog_id:int , seinder_id: int , text : str):
    return {
        "type":"message",
        "dialog_id":dialog_id,
        "from":seinder_id,
        "text":text
    }

