"""Flask and Socket.IO entry point. Run one process with threaded clients."""

import os
from secrets import choice
from threading import RLock
from time import monotonic

from flask import Flask, jsonify, render_template, request
from flask_socketio import SocketIO

from game import ALPHABET, Player, Room, alias
from judge import PUZZLES
from storage import Results


def create_app(results=None, clock=monotonic, timers=True):
    app = Flask(__name__)
    io = SocketIO(app, async_mode="threading", max_http_buffer_size=8192)
    db = results if results is not None else Results()
    rooms, sessions = {}, {}
    lock = RLock()

    @app.get("/")
    def home():
        return render_template("index.html", puzzles=PUZZLES.values())

    @app.get("/leaders")
    def leaders():
        return jsonify(db.leaders())

    def broadcast(room, now):
        for player in room.players:
            if player.sid:
                io.emit("state", room.view(player, now), to=player.sid)

    def finish(room, now):
        row = room.finish(now)
        if row:
            try:
                db.record(*row)
                room.saved = True
            except Exception:
                app.logger.exception("Unable to persist duel %s", room.match)
                room.saved = False
        broadcast(room, now)

    def signal(code, match, when, ending):
        while (remaining := when - clock()) > 0:
            io.sleep(remaining)
        with lock:
            room = rooms.get(code)
            if room and room.match == match and room.phase == "playing":
                if ending:
                    finish(room, clock())
                else:
                    broadcast(room, clock())

    def expire(now):
        for code, room in list(rooms.items()):
            if not any(p.sid for p in room.players) and now - room.touched > 600:
                del rooms[code]

    def disconnect_player(sid, leaving=False):
        if sid not in sessions:
            return
        room, player = sessions.pop(sid)
        if player.sid != sid:
            return
        player.sid = None
        player.ready = False
        room.touched = clock()
        if leaving:
            player.token = None
            if room.phase == "waiting":
                room.players.remove(player)
            if room.mode == "solo" or not any(p.token for p in room.players):
                if room.phase != "playing" or room.mode == "solo":
                    rooms.pop(room.code, None)
                    return
        broadcast(room, clock())

    @io.on("disconnect")
    def disconnected(reason=None):
        with lock:
            disconnect_player(request.sid)

    def enter(data, now):
        sid = request.sid
        if sid in sessions:
            raise ValueError("Leave your current room first.")
        expire(now)
        action = data["action"]
        if action in ("create", "practice"):
            code = "".join(choice(ALPHABET) for _ in range(6))
            while code in rooms:
                code = "".join(choice(ALPHABET) for _ in range(6))
            solo = action == "practice"
            player = Player("You" if solo else alias(data.get("name")), sid)
            room = Room(code, "solo" if solo else "duel", player, now)
            if solo:
                room.start(now, data.get("slug"))
            rooms[code] = room
        else:
            room = rooms.get(str(data.get("code", "")).strip().upper())
            if room is None:
                raise ValueError("Room not found. Check the code or start a new room.")
            if action == "resume":
                player = next((p for p in room.players
                               if p.token and p.token == data.get("token")), None)
                if not player or player.sid:
                    raise ValueError("This seat is unavailable. Join with a room code.")
                player.sid = sid
            else:
                player = Player(alias(data.get("name")), sid)
                room.join(player)
        sessions[sid] = room, player
        room.touched = now
        io.emit("seat", dict(code=room.code, token=player.token), to=sid)
        broadcast(room, now)

    def transition(data):
        if not isinstance(data, dict):
            raise ValueError("Invalid action.")
        now = clock()
        action = data.get("action")
        if action in ("create", "join", "resume", "practice"):
            return enter(data, now)
        if action == "leave":
            disconnect_player(request.sid, leaving=True)
            io.emit("left", to=request.sid)
            return
        if request.sid not in sessions:
            raise ValueError("Join a room first.")
        room, player = sessions[request.sid]
        if data.get("match") != room.match:
            raise ValueError("That round has ended.")
        if room.phase == "playing" and room.deadline and now >= room.deadline:
            return finish(room, now)
        if action == "ready":
            room.ready(player, now)
            if timers and room.phase == "playing":
                for when, end in ((room.started, False), (room.deadline, True)):
                    io.start_background_task(signal, room.code, room.match, when, end)
        elif action == "submit":
            room.submit(player, data.get("values"), now)
        elif action == "replay":
            io.emit("trace", room.replay(data.get("index")), to=request.sid)
            return
        elif action == "reveal" and room.mode == "solo" and room.phase == "playing":
            return finish(room, now)
        elif action == "next" and room.mode == "solo" and room.phase == "finished":
            room.start(now, data.get("slug"))
        elif action != "sync":
            raise ValueError("Action unavailable for this round.")
        broadcast(room, now)

    @io.on("play")
    def play(data=None):
        with lock:
            try:
                transition(data)
            except ValueError as exc:
                io.emit("notice", str(exc), to=request.sid)

    return app, io


if __name__ == "__main__":
    app, socketio = create_app()
    socketio.run(app, host=os.getenv("HOST", "127.0.0.1"),
                 port=int(os.getenv("PORT", "5000")), allow_unsafe_werkzeug=True)
