import os
import requests
import logging
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

def send(title, body, is_emergency=False):
    """发送全渠道通知"""
    logger.info(f"🔔 发送通知: {title}")
    
    # 1. Telegram
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN")
    tg_chat_id = os.getenv("TELEGRAM_CHAT_ID")
    tg_topic_id = os.getenv("TELEGRAM_TOPIC_ID")
    
    if tg_token and tg_chat_id:
        try:
            prefix = "🚨 <b>紧急</b> 🚨\n" if is_emergency else "ℹ️ <b>Alpha</b>\n"
            payload = {
                "chat_id": tg_chat_id,
                "text": f"{prefix}<b>{title}</b>\n\n{body}",
                "parse_mode": "HTML",
                "disable_web_page_preview": True
            }
            if tg_topic_id: payload["message_thread_id"] = int(tg_topic_id)
            requests.post(f"https://api.telegram.org/bot{tg_token}/sendMessage", json=payload, timeout=10)
        except Exception as e:
            logger.error(f"TG 发送失败: {e}")

    # 2. WxPusher
    wx_token = os.getenv("WXPUSHER_APP_TOKEN")
    wx_uid = os.getenv("WXPUSHER_UID")
    if wx_token and wx_uid:
        try:
            requests.post("https://wxpusher.zjiecode.com/api/send/message", json={
                "appToken": wx_token,
                "content": f"<h3>{title}</h3><p>{body.replace(chr(10), '<br>')}</p>",
                "contentType": 2, 
                "uids": [wx_uid]
            }, timeout=10)
        except Exception: pass

    # 3. Pushover
    p_user = os.getenv("PUSHOVER_USER_KEY")
    p_token = os.getenv("PUSHOVER_APP_TOKEN")
    if p_user and p_token:
        try:
            payload = {
                "token": p_token, "user": p_user, "title": title, "message": body,
                "priority": "2" if is_emergency else "0", 
                "sound": "siren" if is_emergency else "pushover"
            }
            if is_emergency: payload.update({"retry": "30", "expire": "300"})
            requests.post("https://api.pushover.net/1/messages.json", data=payload, timeout=10)
        except Exception: pass