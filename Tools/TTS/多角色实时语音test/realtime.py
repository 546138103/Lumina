"""Seeduplex microphone bridge. Stdout is the Unity JSON-lines channel."""
import base64
import json
import os
import queue
import sys
import threading

VOICES = {
    "小宇": os.getenv("DOUBAO_XIAOYU_VOICE", "zh_male_xiaotian_jupiter_bigtts"),
    "小禾": os.getenv("DOUBAO_XIAOHE_VOICE", "zh_female_xiaohe_jupiter_bigtts"),
}
TOOL = {
    "type": "function", "name": "SwitchNPC",
    "description": "当儿童点名或上下文明确需要另一位伙伴发言时，先切换发言人。",
    "parameters": {"type": "object", "properties": {
        "name": {"type": "string", "enum": list(VOICES)}}, "required": ["name"]},
}
GROUP_TOOL = {
    "type": "function", "name": "SpeakInOrder",
    "description": "两位伙伴都要开口时调用一次，按实际发言顺序传入两人的名字和各自的台词。",
    "parameters": {"type": "object", "properties": {
        "turns": {"type": "array", "items": {"type": "object", "properties": {
            "name": {"type": "string", "enum": list(VOICES)},
            "text": {"type": "string"}}, "required": ["name", "text"]}}
    }, "required": ["turns"]},
}


def emit(kind, value):
    print(json.dumps({"kind": kind, "value": value}), flush=True)


def settings(name):
    return {
        "type": "realtime", "model": "1.2.6.1", "tools": [TOOL, GROUP_TOOL],
        "instructions": f"你现在是{name}。场内有小宇和小禾。判断孩子在向谁说话。"
        "如果两人都被点名或孩子要求你们都说，先调用一次SpeakInOrder，"
        "逐人填写台词；要求复述时两人都逐字说指定的话。尊重指定的先后顺序，"
        "否则按点名顺序，未点名默认小宇先。工具执行后本轮结束。"
        "仅需另一人回答时先调用SwitchNPC，等待成功后才以该角色开口。"
        "继续和当前角色说话时直接回答。用简短、温和的中文，每次只说一个建议。",
        "audio": {"input": {"format": {"type": "pcm", "rate": 16000}},
                  "output": {"format": {"type": "pcm_s16le", "rate": 24000},
                             "voice": VOICES[name]}},
    }


def send(ws, kind, **fields):
    ws.send(json.dumps({"type": kind, **fields}))


def expect(ws, kind):
    while True:
        event = json.loads(ws.recv(timeout=10))
        if event["type"] == kind:
            return
        if event["type"] == "error":
            raise RuntimeError(event)


def switch(ws, name, acknowledgements):
    send(ws, "session.update", session=settings(name))
    expect(ws, "session.updated")
    emit("switch", name)
    if acknowledgements.get(timeout=5) != "ok":
        raise RuntimeError("Unity 未确认角色切换")


def speak_line(ws, text, acknowledgements):
    send(ws, "speech_text_buffer.commit", text=text)
    pcm = bytearray()
    while True:
        event = json.loads(ws.recv(timeout=20))
        if event["type"] == "response.output_audio.delta":
            pcm.extend(base64.b64decode(event["delta"]))
        elif event["type"] == "response.output_audio.done" and pcm:
            break
        elif event["type"] == "error":
            raise RuntimeError(event)
    emit("line", base64.b64encode(pcm).decode())
    if acknowledgements.get(timeout=10 + len(pcm) / 48000) != "played":
        raise RuntimeError("Unity 未确认台词播放结束")


def calls(ws, items, acknowledgements, performing):
    results = []
    group_played = False
    for item in items:
        try:
            args = json.loads(item["arguments"])
            if item["name"] == "SpeakInOrder":
                turns = args["turns"]
                if (len(turns) != 2 or {t["name"] for t in turns} != set(VOICES)
                        or not all(isinstance(t["text"], str) and t["text"].strip() for t in turns)):
                    raise ValueError("需要两位角色和台词")
            elif item["name"] != "SwitchNPC" or args["name"] not in VOICES:
                raise ValueError("未知函数或角色")
        except (ValueError, KeyError, TypeError):
            result = "切换失败：未知函数或角色"
        else:
            if item["name"] == "SpeakInOrder":
                performing.set()
                try:
                    for turn in turns:
                        switch(ws, turn["name"], acknowledgements)
                        speak_line(ws, turn["text"], acknowledgements)
                finally:
                    performing.clear()
                group_played = True
                result = "两位伙伴均已说完，本轮结束。"
            else:
                name = args["name"]
                switch(ws, name, acknowledgements)
                result = f"已切换到{name}，请以{name}的身份回应孩子。"
        results.append({"call_id": item["call_id"], "role": "tool",
                        "content": [{"type": "input_text", "text": result}]})
    send(ws, "conversation.item.create", items=results)
    return group_played


def realtime_key():
    name = "DOUBAO_REALTIME_API_KEY"
    key = os.getenv(name, "").strip()
    if key or sys.platform != "win32":
        return key
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as environment:
            value, _ = winreg.QueryValueEx(environment, name)
            return value.strip() if isinstance(value, str) else ""
    except FileNotFoundError:
        return ""


def run():
    key = realtime_key()
    if not key:
        raise RuntimeError("请设置 DOUBAO_REALTIME_API_KEY 后重新启动 Unity")
    import sounddevice as sd
    from websockets.sync.client import connect

    endpoint = "wss://openspeech.bytedance.com/api/v3/duplex/realtime/dialogue"
    with connect(endpoint, additional_headers={"X-Api-Key": key}) as ws:
        acknowledgements = queue.Queue()
        stop = threading.Event()
        performing = threading.Event()

        def read_controls():
            for command in sys.stdin:
                acknowledgements.put(command.strip())
            stop.set()
            acknowledgements.put("closed")
            try:
                send(ws, "session.close")
            except OSError:
                pass

        threading.Thread(target=read_controls, daemon=True).start()
        send(ws, "session.create", session=settings("小禾"))
        expect(ws, "session.created")
        send(ws, "session.update", session=settings("小禾"))
        expect(ws, "session.updated")
        with sd.RawInputStream(samplerate=16000, channels=1, dtype="int16", blocksize=320) as mic:
            def upload():
                try:
                    while not stop.is_set():
                        data, _ = mic.read(320)
                        frame = bytes(len(data)) if performing.is_set() else data
                        send(ws, "input_audio_buffer.append", audio=base64.b64encode(frame).decode())
                except Exception as exc:
                    if not stop.is_set():
                        emit("error", str(exc))
                        ws.close()

            worker = threading.Thread(target=upload, daemon=True)
            worker.start()
            emit("status", "麦克风已连接")
            try:
                group_finished = False
                for message in ws:
                    event = json.loads(message)
                    kind = event["type"]
                    if kind == "response.function_call_arguments.done":
                        if not group_finished:
                            group_finished = calls(ws, event["items"], acknowledgements, performing)
                    elif kind == "session.closed":
                        break
                    elif kind == "response.output_audio.delta" and not group_finished:
                        emit("audio", event["delta"])
                    elif kind == "conversation.item.input_audio_transcription.completed":
                        group_finished = False
                    elif kind in ("input_audio_buffer.speech_started", "response.canceled"):
                        if kind == "input_audio_buffer.speech_started":
                            group_finished = False
                        emit("clear", "")
                    elif kind == "error":
                        raise RuntimeError(event)
            finally:
                stop.set()
                worker.join(timeout=1)


if __name__ == "__main__":
    try:
        run()
    except Exception as error:
        emit("error", str(error))
        sys.exit(1)
