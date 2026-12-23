from question_bank import load_questions, get_random_questions
import socket
import threading
import json
import time

bind_ip = '0.0.0.0'
bind_port = 6000

MAX_PLAYERS = 4
MIN_PLAYERS = 2

current_question = 0
player_answers = {}
player_scores = {}
selected_questions = []
client_list = []
client_lock = threading.Lock()
questions = load_questions()
game_started = False
question_start_time = 0
QUESTION_TIME = 10
question_id = 0
question_finished = False
game_lock = threading.Lock()


print("Question bank loaded:", len(questions))

# 傳送 JSON 訊息給指定玩家
def send_message(sock, msgdict):

    data = (json.dumps(msgdict) + '\n').encode('utf-8')

    sock.sendall(data)


# 廣播 JSON 訊息給所有玩家
def broadcast(msgdict):

    with client_lock:

        for player in client_list:

            try:
                send_message(player["socket"], msgdict)

            except ConnectionError:
                print("Failed to send:", player["nickname"])

def send_question():
    global question_start_time, question_id, question_finished

    with game_lock:
        question_id += 1
        my_question_id = question_id
        question_finished = False

        q = selected_questions[current_question]

        question_start_time = time.monotonic()

    broadcast({
        "type": "question",
        "question_number": current_question + 1,
        "total_questions": 5,
        "question": q["question"],
        "A": q["A"],
        "B": q["B"],
        "C": q["C"],
        "D": q["D"],
        "time_limit": QUESTION_TIME
    })

    threading.Thread(
        target=question_timer,
        args=(my_question_id,),
        daemon=True
    ).start()


def question_timer(my_question_id):
    global current_question, question_finished

    time.sleep(QUESTION_TIME)

    with game_lock:

        if my_question_id != question_id:
            return

        if question_finished:
            return

        question_finished = True

        print("時間到！")

        for player in client_list:
            if player["nickname"] not in player_answers:
                print(player["nickname"], "未作答，得 0 分")

                send_message(player["socket"], {
                    "type": "answer_result",
                    "correct": False,
                    "timeout": True,
                    "score": 0,
                    "total_score": player_scores[player["nickname"]]
                })

        current_question += 1
        player_answers.clear()

        if current_question >= 5:
            game_over = True
        else:
            game_over = False

    if game_over:
        show_ranking()

        broadcast({
            "type": "game_over",
            "message": "遊戲結束！",
            "ranking": sorted(
                player_scores.items(),
                key=lambda item: item[1],
                reverse=True
            )
        })
    else:
        send_question()

def show_ranking():

    ranking = sorted(
        player_scores.items(),
        key=lambda item: item[1],
        reverse=True
    )

    print("\n===== 最終排行榜 =====")

    for i, (nickname, score) in enumerate(ranking, start=1):
        print(f"第 {i} 名：{nickname}，總分：{score:.1f}")

def client_handler(new_sock, addr):
    global selected_questions, game_started, current_question
    global question_finished
    print("Client connected:", addr)

    player = None
    joined = False

    try:
        f = new_sock.makefile('r', encoding='utf-8')

        data = f.readline()

        if not data:
            return

        message = json.loads(data)

        nickname = message["nickname"]

        if not nickname:
            return

        player = {
            "nickname": nickname,
            "socket": new_sock,
            "address": addr,
            "ready": False
        }

        with client_lock:

            if len(client_list) >= MAX_PLAYERS:

                send_message(new_sock, {
                    "type": "error",
                    "message": "Server is full!"
                })

                return

            client_list.append(player)
            joined = True

            player_count = len(client_list)

        print("Player joined:", nickname)
        print("Current players:", player_count)

        send_message(new_sock, {
            "type": "welcome",
            "nickname": nickname
        })


        # 持續接收玩家訊息
        while True:

            data = f.readline()

            if not data:
                break

            message = json.loads(data)


            if message["type"] == "ready":

                with client_lock:

                    if not player["ready"]:
                        player["ready"] = True

                    ready_count = sum(
                        1 for p in client_list
                        if p["ready"]
                    )

                    player_count = len(client_list)

                    should_start = (
                        player_count >= MIN_PLAYERS
                        and ready_count == player_count
                        and not game_started
                    )

                    if should_start:
                        game_started = True

                print(nickname, "is ready!")
                print(f"Ready players: {ready_count}/{player_count}")

                if should_start:

                    print("All players are ready! Game starting!")

                    selected_questions = get_random_questions(questions, 5)

                    for p in client_list:
                        player_scores[p["nickname"]] = 0

                    print("Selected 5 questions!")

                    current_question = 0
                    player_answers.clear()

                    broadcast({
                        "type": "game_start",
                        "message": "All players are ready! Game starting!"
                    })

                    send_question()

            
            elif message["type"] == "answer":

                answer = message["answer"].upper()
                game_over = None

                with game_lock:

                    elapsed_time = time.monotonic() - question_start_time

                    if question_finished:
                        print(nickname, "這題已經結束！")

                    elif elapsed_time > QUESTION_TIME:
                        print(nickname, "回答逾時！")

                    elif nickname in player_answers:
                        print(nickname, "已經回答過了！")

                    else:
                        player_answers[nickname] = answer

                        correct_answer = selected_questions[current_question]["answer"]

                        if answer == correct_answer:
                            print(nickname, "答對了！")

                            N = current_question + 1
                            X = 100 + (N - 1) * 25
                            Y = elapsed_time

                            score =round( X * (1 + 0.1 * (10 - Y)),1)

                            player_scores[nickname] += score

                            print(nickname, "本題得分：", score)
                            print(nickname, "目前總分：", player_scores[nickname])
                            send_message(player["socket"], {
                                    "type": "answer_result",
                                    "correct": True,
                                    "score": score,
                                    "total_score": player_scores[nickname]
                                })
                        else:
                            print(nickname, "答錯了！")
                            print("正確答案是：", correct_answer)
                            send_message(player["socket"], {
                                "type": "answer_result",
                                "correct": False,
                                "correct_answer": correct_answer,
                                "score": 0,
                                "total_score": player_scores[nickname]
                            })

                        if len(player_answers) == len(client_list):

                            question_finished = True
                            current_question += 1
                            player_answers.clear()

                            if current_question >= 5:
                                game_over = True
                            else:
                                game_over = False

                        else:
                            game_over = None

                if game_over is True:
                    show_ranking()

                    broadcast({
                        "type": "game_over",
                        "message": "遊戲結束！",
                        "ranking": sorted(
                            player_scores.items(),
                            key=lambda item: item[1],
                            reverse=True
                        )
                    })

                elif game_over is False:
                    send_question()
                

    except ConnectionError:
        print("Connection lost:", addr)

    finally:

        if joined:

            with client_lock:

                if player in client_list:
                    client_list.remove(player)

                player_count = len(client_list)

            print("Player left:", nickname)
            print("Current players:", player_count)

        new_sock.close()


# 建立 Server
sock = socket.socket(
    socket.AF_INET,
    socket.SOCK_STREAM
)

sock.bind((bind_ip, bind_port))
sock.listen(4)

print("Server started...")
print("Waiting for clients...")

while True:

    new_sock, addr = sock.accept()

    thread = threading.Thread(
        target=client_handler,
        args=(new_sock, addr)
    )

    thread.start()