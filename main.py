import asyncio
import os
import sys
import logging
from datetime import datetime, timedelta, timezone
# 移除 import json

from dotenv import load_dotenv
from twikit import Client
import pytz # 需要 pytz

# 引入我们拆分好的模块
from modules import parser, task_manager, notifier

# 初始化配置
load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True
)
logger = logging.getLogger(__name__)

# 引入北京时区
BJ_TZ = pytz.timezone('Asia/Shanghai')

# Twitter 客户端
twitter_client = Client('en-US')

async def main():
    target_username = os.getenv("TARGET_USER", "binancezh")
    check_interval = int(os.getenv("CHECK_INTERVAL", 900))
    is_test_mode = os.getenv("TEST_MODE", "false").lower() == "true"
    
    cookies = {
        'auth_token': os.getenv("TWITTER_AUTH_TOKEN"),
        'ct0': os.getenv("TWITTER_CT0")
    }
    
    try:
        twitter_client.set_cookies(cookies)
        user = await twitter_client.get_user_by_screen_name(target_username)
        target_user_id = user.id
        logger.info(f"🚀 监控启动 @{target_username} | 测试模式: {is_test_mode}")
    except Exception as e:
        logger.error(f"❌ 初始化失败: {e}")
        return

    # [最终去重机制] 纯内存去重：只在本次运行期间有效
    processed_tweets = set()
    logger.info("📂 启动纯内存模式。注意：程序重启将丢失记录，并重新处理推文。")

    while True:
        try:
            tweets = await twitter_client.get_user_tweets(target_user_id, 'Tweets', count=5)
            now_utc = datetime.now(timezone.utc)

            if tweets:
                for tweet in tweets:
                    # 1. 内存去重 (防止 15 分钟内重复处理)
                    if tweet.id in processed_tweets: continue
                    
                    # 2. 推文发布时间过滤 (24小时内)
                    t_create = datetime.strptime(tweet.created_at, "%a %b %d %H:%M:%S %z %Y")
                    if not is_test_mode and (now_utc - t_create).days >= 1:
                        processed_tweets.add(tweet.id)
                        continue

                    # 3. 解析推文
                    data = parser.parse_tweet(tweet.text, t_create)
                    
                    if data:
                        target_dt = data['datetime']
                        points = data['points']
                        
                        # 4. [核心修复] 活动时间过期检测 (防止报警已过去的活动)
                        now_bj = datetime.now(BJ_TZ)
                        time_since_event = (now_bj - target_dt).total_seconds()
                        
                        # 逻辑：如果非测试模式，且活动已经过去了超过 10 分钟 (600秒)
                        if not is_test_mode and time_since_event > 600:
                            logger.warning(f"⚠️ 捕获旧活动 (时间: {target_dt})，已过期 > 10分钟，跳过。")
                            processed_tweets.add(tweet.id)
                            continue

                        logger.info(f"🎯 命中有效推文: {target_dt}")
                        
                        # 5. 组装消息
                        time_str = target_dt.strftime("%Y-%m-%d %H:%M")
                        highlight_msg = (
                            f"⏰ 时间: <b>{time_str}</b>\n"
                            f"💰 积分: <b>{points}</b>\n"
                            f"------------------\n"
                            f"📝 原文:\n{data['raw_text']}"
                        )

                        # 6. 任务分发
                        if is_test_mode:
                            notifier.send("🛠️ 测试捕获成功", highlight_msg)
                        else:
                            # 生产模式：启动后台任务
                            asyncio.create_task(
                                task_manager.schedule_bombardment_task(
                                    data['datetime'], 
                                    data['points'],
                                    highlight_msg
                                )
                            )
                            logger.info("⚡️ 后台倒计时任务已启动")

                    # 7. 更新内存集合
                    processed_tweets.add(tweet.id)

        except Exception as e:
            logger.error(f"轮询错误: {e}")

        await asyncio.sleep(check_interval)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass