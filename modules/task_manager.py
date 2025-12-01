import asyncio
import logging
from datetime import datetime, timedelta
import pytz
from modules import notifier

logger = logging.getLogger(__name__)
BJ_TZ = pytz.timezone('Asia/Shanghai')

async def schedule_bombardment_task(target_dt, points):
    """
    后台任务：
    1. 发送确认通知
    2. 睡眠直到 T-5 分钟
    3. 每分钟发送轰炸消息
    """
    time_str = target_dt.strftime("%Y-%m-%d %H:%M")
    msg_body = f"时间: {time_str}\n门槛: {points} 积分"
    
    # 1. 发送首次确认
    notifier.send("✅ 已加入日程", f"活动于 {time_str} 开始。\n将在开始前 5 分钟启动倒计时。")
    logger.info(f"📅 任务已建立: 目标 {time_str}")

    # 2. 计算睡眠时间 (直到 T-5 分钟)
    while True:
        now = datetime.now(BJ_TZ)
        # 目标时间前 5 分钟
        countdown_start = target_dt - timedelta(minutes=5)
        wait_seconds = (countdown_start - now).total_seconds()

        if wait_seconds > 0:
            # 还没到轰炸时间，睡过去
            logger.info(f"💤 任务挂起，等待 {int(wait_seconds)} 秒...")
            await asyncio.sleep(wait_seconds)
        else:
            # 已经到了 T-5 或者更晚，退出等待循环，开始轰炸
            break

    # 3. 轰炸循环 (T-5 分钟 ~ 开始)
    logger.info("🔥 倒计时阶段启动！")
    
    while True:
        now = datetime.now(BJ_TZ)
        remaining = (target_dt - now).total_seconds()
        
        # 活动已开始
        if remaining <= 0:
            notifier.send("🚨 🔴 活动开始！", f"冲冲冲！\n{msg_body}", is_emergency=True)
            break
        
        # 还在倒计时中
        mins_left = int(remaining / 60) + 1
        logger.info(f"⏰ 倒计时: {mins_left} 分钟")
        notifier.send(f"⏰ 倒计时 {mins_left} 分钟", f"准备好！\n{msg_body}", is_emergency=True)
        
        # 智能睡眠：睡 60 秒，或者剩余时间 (防止最后几秒错过)
        sleep_time = min(60, remaining)
        await asyncio.sleep(sleep_time)

    logger.info("✅ 任务结束")