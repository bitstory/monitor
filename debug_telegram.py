import os
import requests
from dotenv import load_dotenv

# 加载 .env
load_dotenv()

def debug_tg():
    print("\n--- 🕵️ Telegram 诊断模式 ---")
    
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    topic_id = os.getenv("TELEGRAM_TOPIC_ID")

    print(f"Token: {token[:10]}..." if token else "❌ Token 未设置")
    print(f"Chat ID: {chat_id}")
    print(f"Topic ID: {topic_id if topic_id else '未设置 (默认发送到群普通区)'}")

    if not token or not chat_id:
        print("❌ 错误: 请先在 .env 中填好 Token 和 Chat ID")
        return

    # 构造请求
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": "🚨 <b>测试消息</b>\n如果看到这条消息，说明 Topic 配置正确。",
        "parse_mode": "HTML"
    }
    
    # 如果有 Topic ID，加入参数
    if topic_id:
        try:
            payload["message_thread_id"] = int(topic_id)
            print(f"ℹ️ 尝试发送到 Topic: {topic_id}")
        except ValueError:
            print(f"❌ 错误: Topic ID 必须是数字，你填的是: {topic_id}")
            return

    try:
        print("⏳ 正在请求 Telegram API...")
        resp = requests.post(url, json=payload, timeout=10)
        
        # 打印关键结果
        print(f"HTTP 状态码: {resp.status_code}")
        print(f"API 返回原始内容: {resp.text}")

        data = resp.json()
        if data.get("ok"):
            print("✅ 发送成功！请检查群组。")
        else:
            print("❌ 发送失败！请对照下表查错：")
            desc = data.get("description", "")
            if "chat not found" in desc:
                print("  -> 原因: Chat ID 填错了。超级群 ID 必须以 -100 开头。")
            elif "message thread not found" in desc:
                print("  -> 原因: Topic ID 填错了，或者该 Topic 已被删除。")
            elif "Unauthorized" in desc:
                print("  -> 原因: Token 填错了。")
            elif "bot was kicked" in desc:
                print("  -> 原因: 机器人不在群里，或者被踢了。")
            elif "topic_closed" in desc:
                 print("  -> 原因: 该 Topic 已关闭，无法发送。")
            else:
                print(f"  -> 原因: {desc}")

    except Exception as e:
        print(f"❌ 网络请求异常: {e}")

if __name__ == "__main__":
    debug_tg()