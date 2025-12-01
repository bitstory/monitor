import re
from datetime import datetime
import pytz

BJ_TZ = pytz.timezone('Asia/Shanghai')

def parse_tweet(text, created_at_dt):
    """
    解析推文，返回结构化数据。如果不匹配返回 None
    """
    # 1. 关键词初筛
    if "alpha" not in text.lower():
        return None
    
    data = {
        "datetime": None,
        "points": 0,
        "raw_text": text
    }

    # 2. 提取积分
    points_match = re.search(r"持有至少\s*(\d+)", text)
    if points_match:
        data["points"] = int(points_match.group(1))
    else:
        return None # 没积分通常不是规则贴

    # 3. 提取时间
    # 格式 A: 2025 年 11 月 30 日 17:00
    full_date = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日.*?(\d{1,2}:\d{2})", text)
    # 格式 B: 今天下午 17:00
    today_time = re.search(r"今天.*?(\d{1,2}:\d{2})", text)

    try:
        if full_date:
            y, m, d, t = full_date.groups()
            dt_str = f"{y}-{m}-{d} {t}"
            data["datetime"] = BJ_TZ.localize(datetime.strptime(dt_str, "%Y-%m-%d %H:%M"))
        elif today_time:
            t = today_time.group(1)
            # 使用推文发布日的日期
            tweet_bj = created_at_dt.astimezone(BJ_TZ)
            dt_str = f"{tweet_bj.year}-{tweet_bj.month}-{tweet_bj.day} {t}"
            data["datetime"] = BJ_TZ.localize(datetime.strptime(dt_str, "%Y-%m-%d %H:%M"))
        else:
            return None # 没找到时间
    except Exception:
        return None

    return data