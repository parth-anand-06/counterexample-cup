# Counterexample Cup

[![Game checks](https://github.com/parth-anand-06/counterexample-cup/actions/workflows/test.yml/badge.svg)](https://github.com/parth-anand-06/counterexample-cup/actions/workflows/test.yml)

Find the smallest input that makes a Python algorithm return the wrong answer. Practice at your own pace or race a friend in a 60-second duel. After the reveal, step through the code and watch the variables change.

![Counterexample Cup game lobby](docs/lobby.png)

## Try a round

Choose **Solo practice → Strictly Increasing**. The function should find the length of the longest strictly increasing subsequence. The code uses `<=` where it should use `<`, so it mistakenly treats a repeated value as an increase.

| Your input | Correct answer | Buggy answer | Outcome |
| --- | ---: | ---: | --- |
| `[0, 1, 2]` | 3 | 3 | Both agree. Try again. |
| `[0, 1, 1, 2]` | 3 | 4 | Counterexample of length 4 |
| `[1, 1]` | 1 | 2 | Counterexample of length 2 |

One number always gives a subsequence of length one, so length two is optimal. Select **Reveal solution → Replay & step through** and pick the attempt you want to inspect. The highlighted line is about to execute. The final snapshot shows the returned value.

![Step through the algorithm and inspect its local variables](docs/replay.png)

## Run locally

Use Python 3.11 or newer. The browser assets are included. You can play offline after installing the Python dependencies.

```sh
git clone https://github.com/parth-anand-06/counterexample-cup.git
cd counterexample-cup
```

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Open [the local lobby](http://127.0.0.1:5000). The default address is local to this computer. Set `PORT` to change the port. Stop the server with Ctrl+C.

## Play a duel

1. Open the lobby in two separate browser windows on the same computer. For players on different computers, both need access to the same running server.
2. One player selects **Create room**, chooses a nickname and shares the six-character code. The other selects **Join room** and enters a different nickname and that code.
3. Both select **I'm ready**. After a three-second countdown, both see the same randomly selected puzzle. The server starts the 60-second timer.
4. Type a list or use the number buttons. You can try as many arrays as time allows. Each new personal best replaces the previous one. During play, opponents see scores while the arrays stay private.
5. The shortest valid array wins. If both players reach the same length, the first submission accepted at that length wins. If neither finds a counterexample, the round has no winner.
6. Compare both answers, inspect the last 60 attempts from the round and vote for a rematch. A rematch uses a different puzzle.

Refreshing the same tab restores a seat while the room exists. Leaving explicitly gives up the seat. The last accepted best still counts. Solo progress stays in the browser. The leaderboard groups wins by case-insensitive nickname, with the fastest winning submission breaking ties.

## How the judge works

Players submit one to six integers from `{-1, 0, 1, 2}`. The server rejects other values, booleans, floats and nested arrays. It runs only the functions defined in [challenges.py](challenges.py). The displayed Python is extracted from the same function the judge executes.

For each puzzle, the search space contains **4 + 16 + 64 + 256 + 1,024 + 4,096 = 5,460** arrays. The judge compares the reference implementation against the flawed implementation, trying shorter arrays first. It caches the first disagreement as one provably shortest example within this domain. Other arrays of that length can be equally good.

The nine puzzles cover increasing subsequences, maximum subarray sum, majority voting, index pairs, palindrome deletion, sorted rotations, two sliding-window problems and greedy jumps.

| Component | Responsibility |
| --- | --- |
| [app.py](app.py) | Flask routes, Socket.IO events, reconnect tokens and countdowns |
| [game.py](game.py) | Player state, rooms, deadlines, private views and scoring |
| [judge.py](judge.py) | Input validation, output comparison and minimum search |
| [replay.py](replay.py) | Line and variable snapshots from the selected puzzle function |
| [storage.py](storage.py) | Completed duel results and the top 20 nicknames |
| [static/play.js](static/play.js) | Browser interaction, live score display and replay controls |

## Use MySQL

By default the app creates a local SQLite database at `instance/cup.sqlite3`. To use MySQL, create an empty database and supply an application account with table creation, SELECT, INSERT and UPDATE privileges for that database. The app initializes the table at startup.

Set the following environment variables before starting the server. The PowerShell example uses an existing local database named `cup_game` and a user named `cup_app`.

```powershell
$env:MYSQL_HOST = "127.0.0.1"
$env:MYSQL_PORT = "3306"
$env:MYSQL_DATABASE = "cup_game"
$env:MYSQL_USER = "cup_app"
$env:MYSQL_PASSWORD = (Get-Credential -UserName $env:MYSQL_USER -Message "MySQL account").GetNetworkCredential().Password
.\.venv\Scripts\python.exe app.py
```

Setting `MYSQL_DATABASE` selects MySQL. Configuration errors surface at startup. The two databases keep separate standings.

## Tests and operating limits

Run `python -m unittest discover -v` in the virtual environment. The tests exercise all **49,140** puzzle and input combinations, as well as invalid submissions, deadlines, rematches, replay privacy, room isolation, reconnection and persistent scoring.

This build is designed for local and small-group games. Active rooms and replays live in one Python process and disappear on restart. Winning nicknames are public aliases without account verification. The bundled development server is intended for local use. Internet hosting would need a production server with WebSocket support, HTTPS, request limits and a plan for player identity. GitHub hosts the source code.

The browser uses the [Socket.IO client](static/socket.io.min.js) under its included MIT license and [Space Grotesk](static/SpaceGrotesk-OFL.txt) under the SIL Open Font License.
