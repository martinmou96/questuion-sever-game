
import socket
import threading
import json

remote_ip = '127.0.0.1'
remote_port = 6000

sock = socket.socket(
    socket.AF_INET,
    socket.SOCK_STREAM
)

sock.connect((remote_ip, remote_port))

print("Connected to server!")

# 建立讀取 Socket 的檔案物件
f = sock.makefile('r', encoding='utf-8')


# 傳送 JSON 訊息
def send_message(msgdict):

    data = (json.dumps(msgdict) + '\n').encode('utf-8')

    sock.sendall(data)


# 持續接收 Server 訊息
def receive_message():

    while True:
        try:
            data = f.readline()

            if not data:
                print("Server disconnected!")
                break

            message = json.loads(data)

            if message["type"] == "welcome":
                print("\nWelcome,", message["nickname"])

            elif message["type"] == "game_start":
                print("\n", message["message"])

            elif message["type"] == "error":
                print("\nError:", message["message"])

            elif message["type"] == "question":
                print(f"\n第 {message['question_number']} 題 / 共 {message['total_questions']} 題")
                print(message["question"])
                print("A.", message["A"])
                print("B.", message["B"])
                print("C.", message["C"])
                print("D.", message["D"])

            elif message["type"] == "answer_result":

                if message.get("timeout"):
                    print("\n時間到！你沒有作答。")

                elif message["correct"]:
                    print("\n答對了！")

                else:
                    print("\n答錯了！")
                    print("正確答案：", message["correct_answer"])

                print("本題得分：", message["score"])
                print("目前總分：", message["total_score"])

            elif message["type"] == "game_over":
                print("\n" + message["message"])
                print("\n===== 最終排行榜 =====")

                for i, (nickname, score) in enumerate(
                    message["ranking"], start=1
                ):
                    print(f"第 {i} 名：{nickname}，總分：{score:.1f}")

        except ConnectionError:
            print("Connection lost!")
            break


# 輸入暱稱
nickname = input("Enter nickname: ")

send_message({
    "type": "join",
    "nickname": nickname
})


# 建立接收 Thread
receive_thread = threading.Thread(
    target=receive_message,
    daemon=True
)

receive_thread.start()


# 持續輸入指令
while True:
    command = input("Enter command (ready / answer / quit): ")

    if command == "ready":
        send_message({"type": "ready"})

    elif command == "answer":
        answer = input("請輸入答案 (A/B/C/D): ").upper()

        if answer in ["A", "B", "C", "D"]:
            send_message({
                "type": "answer",
                "answer": answer
            })
        else:
            print("答案只能輸入 A、B、C、D！")

    elif command == "quit":
        break

    else:
        print("Unknown command!")


sock.close()
print("Disconnected.")
