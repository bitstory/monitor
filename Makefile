# 定义变量
PYTHON = python3
APP_NAME = main.py
LOG_FILE = app.log
PID_FILE = monitor.pid

# 默认目标 (直接输入 make 时执行)
.PHONY: help
help:
	@echo "管理命令如下:"
	@echo "  make start   - 后台启动监控程序 (nohup)"
	@echo "  make stop    - 停止程序"
	@echo "  make restart - 重启程序"
	@echo "  make status  - 查看运行状态"
	@echo "  make logs    - 查看实时日志 (Ctrl+C 退出)"
	@echo "  make clean   - 清理日志文件"

# 启动程序 (后台运行，不被 SSH 断开影响)
.PHONY: start
start:
	@if [ -f $(PID_FILE) ]; then \
		echo "⚠️  程序似乎已经在运行中 (PID: $$(cat $(PID_FILE)))"; \
		echo "    如果确定未运行，请先运行 make stop 或手动删除 $(PID_FILE)"; \
	else \
		echo "🚀 正在启动 $(APP_NAME)..."; \
		nohup $(PYTHON) -u $(APP_NAME) > $(LOG_FILE) 2>&1 & echo $$! > $(PID_FILE); \
		echo "✅ 启动成功! PID: $$(cat $(PID_FILE))"; \
		echo "    日志文件: $(LOG_FILE)"; \
	fi

# 停止程序
.PHONY: stop
stop:
	@if [ -f $(PID_FILE) ]; then \
		echo "🛑 正在停止 PID $$(cat $(PID_FILE))..."; \
		kill $$(cat $(PID_FILE)) || true; \
		rm $(PID_FILE); \
		echo "✅ 已停止"; \
	else \
		echo "⚠️  未找到 PID 文件，程序可能未运行"; \
	fi

# 重启
.PHONY: restart
restart: stop start

# 查看状态
.PHONY: status
status:
	@if [ -f $(PID_FILE) ]; then \
		PID=$$(cat $(PID_FILE)); \
		if ps -p $$PID > /dev/null; then \
			echo "🟢 程序正在运行 (PID: $$PID)"; \
			echo "    运行时长: $$(ps -p $$PID -o etime= | xargs)"; \
		else \
			echo "🔴 PID 文件存在 ($$PID)，但进程不存在 (可能已崩溃)"; \
			echo "    建议运行 make stop 清理残留文件"; \
		fi \
	else \
		echo "⚪ 程序未运行"; \
	fi

# 查看日志 (类似于 tail -f)
.PHONY: logs
logs:
	@echo "📜 正在查看日志 (按 Ctrl+C 退出)..."
	@tail -f $(LOG_FILE)

# 清理日志
.PHONY: clean
clean:
	@echo "🧹 清理日志文件..."
	@rm -f $(LOG_FILE)
	@echo "✅ 完成"