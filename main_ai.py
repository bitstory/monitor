import asyncio
import json
import sys 
import os
import time
import logging
from datetime import datetime, timedelta, timezone
import pytz
import requests
from dotenv import load_dotenv

# 引入第三方库
from twikit import Client
from openai import OpenAI

# 1. 初始化配置与日志
load_dotenv() # 加载 .env 文件
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[logging.StreamHandler(sys.stdout)], # 强制输出到标准输出
    force=True # 强制覆盖之前的配置
)

logger = logging.getLogger(__name__)

# 全局客户端
ai_client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
)
twitter_client = Client('en-US')

# 2. 核心功能函数

def send_notification(title, body, is_emergency=False):
    """
    发送通知，支持 Pushover (强提醒) 和 Bark
    """
    logger.info(f"🔔 发送通知: {title} - {body}")
    
    # 渠道 A: Pushover
    p_user = os.getenv("PUSHOVER_USER_KEY")
    p_token = os.getenv("PUSHOVER_APP_TOKEN")
    if p_user and p_token:
        try:
            priority = "2" if is_emergency else "0" # 2级为紧急，突破静音
            retry = "30" if is_emergency else None
            expire = "300" if is_emergency else None
            
            payload = {
                "token": p_token,
                "user": p_user,
                "title": title,
                "message": body,
                "priority": priority,
                "sound": "siren" if is_emergency else "pushover"
            }
            if is_emergency:
                payload["retry"] = retry
                payload["expire"] = expire
                
            requests.post("https://api.pushover.net/1/messages.json", data=payload)
        except Exception as e:
            logger.error(f"Pushover 发送失败: {e}")

    # 渠道 B: Bark (iOS)
    bark_url = os.getenv("BARK_URL")
    if bark_url:
        try:
            # 拼接 URL: base/title/body
            # 如果是紧急，添加参数
            params = "?sound=alarm&level=time-sensitive" if is_emergency else ""
            full_url = f"{bark_url.rstrip('/')}/{title}/{body}{params}"
            requests.get(full_url)
        except Exception as e:
            logger.error(f"Bark 发送失败: {e}")

def extract_info_via_ai(tweet_text):
    """
    使用 LLM 提取结构化数据
    """
    prompt = f"""
    分析推文内容: "{tweet_text}"
    
    提取任务 (必须满足所有条件):
    1. 推文包含 "Alpha" (忽略大小写)。
    2. 推文包含具体的时间。
    3. 推文包含 "积分" 或 "分数" 相关要求。
    
    如果满足，请提取以下字段并返回 JSON (不要返回 Markdown):
    - is_match: true
    - datetime: "YYYY-MM-DD HH:MM:SS" (将推文中的时间转换为北京时间 UTC+8)
    - points: (数字) 积分要求
    - token_amount: (字符串) 代币数量
    
    如果不满足条件，仅返回: {{"is_match": false}}
    """
    
    try:
        response = ai_client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0
        )
        return json.loads(response.choices[0].message.content)
    except Exception as e:
        logger.error(f"AI 解析失败: {e}")
        return {"is_match": False}

async def monitor_loop():
    """
    主监控循环 (已添加 2 天时间过滤)
    """
    target_username = os.getenv("TARGET_USER", "binancezh")
    check_interval = int(os.getenv("CHECK_INTERVAL", 900))
    
    cookies = {
        'auth_token': os.getenv("TWITTER_AUTH_TOKEN"),
        'ct0': os.getenv("TWITTER_CT0")
    }
    
    try:
        twitter_client.set_cookies(cookies)
        logger.info("✅ Cookie 加载成功，正在连接...")
        
        logger.info(f"🔍 正在查询用户 @{target_username} 的数字 ID...")
        user = await twitter_client.get_user_by_screen_name(target_username)
        target_user_id = user.id
        logger.info(f"✅ 获取成功! ID: {target_user_id}")

    except Exception as e:
        logger.error(f"❌ 初始化失败: {e}")
        return

    logger.info(f"🚀 开始监控 @{target_username} (过滤最近48小时)...")
    send_notification("监控启动", f"监听 {target_username}，仅处理最近2天推文")

    processed_tweets = set()

    while True:
        try:
            tweets = await twitter_client.get_user_tweets(target_user_id, 'Tweets', count=5)
            
            if not tweets:
                logger.warning("未获取到推文")
            
            # 获取当前的 UTC 时间
            now_utc = datetime.now(timezone.utc)

            for tweet in tweets:
                if tweet.id in processed_tweets:
                    continue
                
                # =========== [新增功能] 时间过滤器 ===========
                try:
                    # 推特通常返回格式: "Fri Nov 29 10:00:00 +0000 2025"
                    # 我们解析它
                    tweet_created_at = datetime.strptime(tweet.created_at, "%a %b %d %H:%M:%S %z %Y")
                    
                    # 计算推文距离现在多久
                    time_diff = now_utc - tweet_created_at
                    
                    # 如果推文超过 2 天 (48小时)，直接忽略
                    if time_diff.days >= 2:
                        logger.debug(f"🗑️ 跳过过期推文 (发布于 {time_diff.days} 天前)")
                        processed_tweets.add(tweet.id) # 标记为已读，以后不再检查
                        continue
                        
                except Exception as e:
                    logger.warning(f"⚠️ 时间解析失败，跳过过滤: {e}")
                # ===========================================

                text = tweet.text
                
                # 1. 关键词初筛
                if 'alpha' in text.lower() and ('积分' in text or '分数' in text):
                    logger.info(f"🔎 [新推文] 发现关键词: {text[:30]}...")
                    
                    data = extract_info_via_ai(text)
                    
                    if data.get('is_match'):
                        logger.info(f"🎯 捕获目标! 数据: {data}")
                        processed_tweets.add(tweet.id)
                        
                        bj_tz = pytz.timezone('Asia/Shanghai')
                        target_time_str = data['datetime']
                        target_dt = datetime.strptime(target_time_str, "%Y-%m-%d %H:%M:%S")
                        target_dt = bj_tz.localize(target_dt)
                        
                        now = datetime.now(bj_tz)
                        alarm_dt = target_dt - timedelta(minutes=2)
                        wait_seconds = (alarm_dt - now).total_seconds()
                        
                        info_msg = f"时间: {target_time_str}\n门槛: {data['points']}\n奖励: {data['token_amount']}"
                        
                        if wait_seconds > 0:
                            logger.info(f"⏳ 等待 {int(wait_seconds)} 秒后报警...")
                            send_notification("捕获 Alpha (等待中)", info_msg)
                            await asyncio.sleep(wait_seconds)
                            send_notification("🚨 Alpha 马上开始！", f"剩2分钟！\n{info_msg}", is_emergency=True)
                        elif -120 < wait_seconds <= 0:
                            send_notification("🚨 紧急：活动开始！", info_msg, is_emergency=True)
                        else:
                            logger.info("⚠️ 活动已过期")
                
                processed_tweets.add(tweet.id)
            
        except Exception as e:
            logger.error(f"循环错误: {e}")

        await asyncio.sleep(check_interval)
      
if __name__ == "__main__":
    try:
        asyncio.run(monitor_loop())
    except KeyboardInterrupt:
        logger.info("程序已停止")