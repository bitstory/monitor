import sys
import os
import asyncio

# 强制让 print 立即输出，不缓存
def log(msg):
    print(f"[DEBUG] {msg}", flush=True)

log("1. 程序开始启动...")

try:
    from dotenv import load_dotenv
    log("2. 导入 dotenv 成功")
except ImportError:
    log("❌ 错误: 未安装 python-dotenv，请运行 pip install python-dotenv")
    sys.exit(1)

try:
    from twikit import Client
    log("3. 导入 twikit 成功")
except ImportError:
    log("❌ 错误: 未安装 twikit，请运行 pip install twikit")
    sys.exit(1)

# 加载 .env
load_dotenv()
log("4. 尝试加载 .env 文件...")

auth_token = os.getenv("TWITTER_AUTH_TOKEN")
ct0 = os.getenv("TWITTER_CT0")

if not auth_token or not ct0:
    log("❌ 错误: .env 读取失败！")
    log(f"   TWITTER_AUTH_TOKEN: {'✅ 有值' if auth_token else '❌ 空'}")
    log(f"   TWITTER_CT0: {'✅ 有值' if ct0 else '❌ 空'}")
    log("   请检查 .env 文件是否在当前目录下，且内容格式正确。")
    sys.exit(1)
else:
    log(f"5. 环境变量读取成功 (Token: {auth_token[:5]}...)")

async def test_connection():
    log("6. 正在初始化 Twitter 客户端...")
    client = Client('en-US')
    
    # 设置 Cookie
    cookies = {
        'auth_token': auth_token,
        'ct0': ct0
    }
    client.set_cookies(cookies)
    log("7. Cookie 已设置，正在尝试请求 @binancezh 的推文...")
    
    try:
        # 获取推文
        tweets = await client.get_user_tweets('binancezh', 'Tweets', count=1)
        
        if not tweets:
            log("⚠️ 警告: 请求成功但未返回推文 (可能是空账号或 Cookie 失效)")
        else:
            text = tweets[0].text.replace('\n', ' ')
            log("✅ 成功连通！")
            log(f"   最新推文预览: {text[:50]}...")
            
    except Exception as e:
        log(f"❌ 请求失败: {e}")
        log("   可能原因: Cookie 过期、网络不通、或 IP 被推特风控。")

if __name__ == "__main__":
    log("8. 进入异步循环...")
    asyncio.run(test_connection())
    log("9. 测试结束")