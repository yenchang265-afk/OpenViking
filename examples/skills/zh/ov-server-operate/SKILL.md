---
name: ov-server-operate
description: 用於部署和維護 OpenViking 服務，包括配置、安裝、啟動、停止服務和清理資料。需要搭建或管理 OpenViking 服務時使用。
compatibility: OpenViking CLI 已通過 `~/.openviking/ovcli.conf` 完成配置
---

# OpenViking 服務運維

本指南介紹生產環境中部署、管理和維護 OpenViking 服務的標準操作流程。

## 目錄
- 服務配置
- 使用 uv 配置執行環境
- 使用 nohup 啟動服務
- 停止服務
- 清理資料
- 驗證與故障排查

## 服務配置

### 預設路徑與目錄結構

OpenViking 在 `~/.openviking/` 下使用如下標準目錄結構：

```
~/.openviking/
├── ov.conf             # 服務端配置（必需）
├── ovcli.conf          # CLI 客戶端配置
├── ov-venv/            # 由 uv 建立的虛擬環境
├── log/                # 服務日誌目錄
│   ├── openviking-server.log   # 服務程序的標準輸出日誌
│   └── openviking.log          # 服務日誌
└── data/               # 工作區資料（在 ov.conf 中配置）
    ├── ...
    └── ...
```

### 配置檔案

#### 1. 服務端配置（`~/.openviking/ov.conf`）

建立配置檔案，至少包含以下配置。
- 將模型的 `api_key` 佔位符替換為實際使用的 API Key。如果沒有，請使用者按火山引擎方舟平臺的指南獲取。
- 請使用者自行設定 `root_api_key`，替換示例中的佔位符。CLI 連線服務端時使用此金鑰進行身份驗證。

```json
{
  "server": {
    "host": "0.0.0.0",
    "port": 1933,
    "root_api_key": "your-root-api-key"
  },
  "storage": {
    "workspace": "~/.openviking/data/"
  },
  "parsers": {
    "code": {
      "gitlab_domains": ["code.byted.org"],
      "azure_devops_domains": ["ssh.dev.azure.com", "vs-ssh.visualstudio.com"]
    }
  },
  "embedding": {
    "dense": {
        "model": "doubao-embedding-vision-251215",
        "api_key": "your-volcengine-api-key",
        "api_base": "https://ark.cn-beijing.volces.com/api/v3",
        "dimension": 1024,
        "input": "multimodal",
        "provider": "volcengine"
    }
  },
  "vlm": {
    "model": "doubao-seed-1-8-251228",
    "api_key": "your-volcengine-api-key",
    "api_base": "https://ark.cn-beijing.volces.com/api/v3",
    "temperature": 0.0,
    "max_retries": 2,
    "provider": "volcengine",
    "thinking": false
  },
  "log": {
    "level": "INFO",
    "output": "file",
    "rotation": true,
    "rotation_days": 3,
    "rotation_interval": "midnight"
  }
}
```

#### 2. CLI 配置（`~/.openviking/ovcli.conf`）

客戶端從本機連線時使用以下配置：

```json
{
  "url": "http://localhost:1933",
  "api_key": "your-root-api-key"
}
```

遠端連線時，將 `url` 設為遠端服務地址（例如伺服器的彈性公網 IP）。

## 使用 uv 配置執行環境

### 第一步：安裝 uv（如果尚未安裝）

```bash
# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# 驗證安裝是否成功
uv --version
```

### 第二步：建立虛擬環境

在 `~/.openviking/ov-venv` 下建立獨立的虛擬環境：

```bash
# 使用 Python 3.10 或更高版本建立虛擬環境
cd ~/.openviking
uv venv --python 3.12 ov-venv
```

### 第三步：啟用虛擬環境並安裝 OpenViking

```bash
# 啟用虛擬環境
source ~/.openviking/ov-venv/bin/activate

# 安裝或升級至最新版 openviking
uv pip install --upgrade openviking --force-reinstall

# 驗證安裝是否成功
which openviking-server
openviking-server --version
openviking-server --help
```

### 第四步：建立日誌目錄

```bash
mkdir -p ~/.openviking/log
```

## 使用 nohup 啟動服務

### 標準啟動流程

```bash
# 1. 啟用虛擬環境
source ~/.openviking/ov-venv/bin/activate

# 2. 確保日誌目錄存在
mkdir -p ~/.openviking/log

# 3. 使用 nohup 啟動服務
nohup openviking-server \
    > ~/.openviking/log/openviking-server.log 2>&1 &

# 4. 儲存程序 ID，供後續操作使用
echo $! > ~/.openviking/server.pid

# 5. 10 秒後檢查啟動狀態
sleep 10
curl -s http://localhost:1933/health
```

### 確認服務正在執行

```bash
# 方法一：檢查健康端點
curl http://localhost:1933/health
# 預期結果：{"status": "ok"}

# 方法二：檢查就緒狀態（包括儲存檢查）
curl http://localhost:1933/ready

# 方法三：檢查程序
ps aux | grep openviking-server | grep -v grep

# 方法四：檢查日誌輸出
tail -10 ~/.openviking/log/openviking-server.log
tail -50 ~/.openviking/log/openviking.log
```

## 停止服務

### 正常停機流程

```bash
# 1. 找到服務程序
ps aux | grep openviking-server | grep -v grep

# 2. 傳送 SIGTERM 訊號，請求正常退出
# 方式 A：使用已儲存的 PID
if [ -f ~/.openviking/server.pid ]; then
    kill $(cat ~/.openviking/server.pid)
    rm ~/.openviking/server.pid
fi

# 方式 B：按程序命令列匹配
pkill -f openviking-server

# 3. 等待程序停止
sleep 3

# 4. 確認服務已停止
ps aux | grep openviking-server | grep -v grep || echo "Server stopped successfully"

# 5. 如果仍在執行，強制終止程序
if pgrep -f openviking-server > /dev/null; then
    echo "Force killing server..."
    pkill -9 -f openviking-server
fi
```

## 清理資料

### 適用場景

以下情況可考慮執行全量資料清理：
1. 升級後的版本不相容舊資料格式
2. 資料損壞或不一致
3. 需要重置為全新狀態
4. 需要回收儲存空間

### 標準清理流程

**重要：刪除資料前務必先備份。**

```bash
# ==========================================
# 第一步：先停止服務
# ==========================================
echo "Step 1: Stopping OpenViking Server..."
if pgrep -f openviking-server > /dev/null; then
    pkill -f openviking-server
    sleep 3
    if pgrep -f openviking-server > /dev/null; then
        pkill -9 -f openviking-server
        sleep 1
    fi
fi

# 確認服務已停止
if pgrep -f openviking-server > /dev/null; then
    echo "ERROR: Server still running! Cannot proceed."
    exit 1
fi
echo "✓ Server stopped"

# ==========================================
# 第二步：建立備份（必需）
# ==========================================
echo ""
echo "Step 2: Creating backup..."
BACKUP_DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR=~/.openviking/backup_${BACKUP_DATE}

mkdir -p ${BACKUP_DIR}

# 備份配置檔案
cp ~/.openviking/ov.conf ${BACKUP_DIR}/ 2>/dev/null || true
cp ~/.openviking/ovcli.conf ${BACKUP_DIR}/ 2>/dev/null || true

# 如果工作區存在，則備份工作區
WORKSPACE=$(python3 -c '
import json
import os
config_path = os.path.expanduser("~/.openviking/ov.conf")
if os.path.exists(config_path):
    with open(config_path) as f:
        cfg = json.load(f)
        ws = cfg.get("storage", {}).get("workspace", "./data")
        print(os.path.expanduser(ws))
' 2>/dev/null || echo "~/.openviking/data")

if [ -d "${WORKSPACE}" ]; then
    echo "Backing up workspace: ${WORKSPACE}"
    tar -czf ${BACKUP_DIR}/workspace_backup.tar.gz -C $(dirname ${WORKSPACE}) $(basename ${WORKSPACE})
fi

# 備份日誌
if [ -d ~/.openviking/log ]; then
    cp -r ~/.openviking/log ${BACKUP_DIR}/ 2>/dev/null || true
fi

echo "✓ Backup created at: ${BACKUP_DIR}"
ls -lh ${BACKUP_DIR}/

# ==========================================
# 第三步：確認刪除
# ==========================================
echo ""
echo "=========================================="
echo "WARNING: ABOUT TO DELETE ALL DATA!"
echo "=========================================="
echo "Workspace to delete: ${WORKSPACE}"
echo "Backup location: ${BACKUP_DIR}"
echo ""
read -p "Type 'DELETE' to confirm data removal: " CONFIRM

if [ "${CONFIRM}" != "DELETE" ]; then
    echo "Cleanup cancelled. Backup preserved at ${BACKUP_DIR}"
    exit 0
fi

# ==========================================
# 第四步：刪除資料
# ==========================================
echo ""
echo "Step 4: Deleting data..."

# 刪除工作區
if [ -d "${WORKSPACE}" ]; then
    echo "Deleting workspace: ${WORKSPACE}"
    rm -rf "${WORKSPACE}"
fi

# 可選：如需刪除舊日誌，請取消以下兩行的註釋
# echo "Deleting old log..."
# rm -rf ~/.openviking/log/*

# 清理臨時檔案
rm -f ~/.openviking/server.pid

echo "✓ Data deleted successfully"

# ==========================================
# 第五步：完成清理
# ==========================================
echo ""
echo "=========================================="
echo "Cleanup Complete!"
echo "=========================================="
echo "Backup preserved at: ${BACKUP_DIR}"
echo ""
echo "Next steps:"
echo "1. Reconfigure ov.conf if needed"
echo "2. Start the server: openviking-server"
echo "3. Verify with: curl http://localhost:1933/health"
echo ""
echo "To restore from backup:"
echo "  tar -xzf ${BACKUP_DIR}/workspace_backup.tar.gz -C $(dirname ${WORKSPACE})"
```

### 快速清理（僅限開發環境）

```bash
# 警告：僅限開發環境使用！
# 此流程不建立備份，執行後資料將丟失！

# 1. 停止服務
pkill -f openviking-server
sleep 2
pkill -9 -f openviking-server 2>/dev/null || true

# 2. 刪除工作區（按需調整路徑）
rm -rf ~/.openviking/data

# 3. 清理 PID 檔案及臨時檔案
rm -f ~/.openviking/server.pid

echo "Quick cleanup complete"
```

## 驗證與故障排查

### 健康檢查

```bash
# 基礎健康檢查（始終可用）
curl http://localhost:1933/health
# 預期結果：{"status": "ok"}

# 就緒檢查（驗證各元件）
curl http://localhost:1933/ready
# 預期結果：{"status": "ready", "checks": {"agfs": "ok", "vectordb": "ok", "api_key_manager": "ok"}}

# 通過 CLI 檢視系統狀態（應已配置 ~/.openviking/ovcli.conf）
ov status
```

### 常見問題與解決方法

#### 問題：服務無法啟動

**排查：**
```bash
# 1. 檢查埠是否被佔用
lsof -i :1933
netstat -tulpn | grep 1933

# 2. 在日誌中查詢錯誤
tail -10 ~/.openviking/log/openviking-server.log
tail -100 ~/.openviking/log/openviking.log


# 3. 驗證配置檔案是否為有效 JSON
python3 -c 'import json, os; json.load(open(os.path.expanduser("~/.openviking/ov.conf"))); print("Config is valid")'

# 4. 檢查虛擬環境
source ~/.openviking/ov-venv/bin/activate
which openviking-server
pip list | grep openviking
```

**處理：**
```bash
# 如果埠衝突，可終止佔用埠的程序，或改用其他埠
lsof -ti :1933 | xargs kill -9 2>/dev/null || true

# 或改用其他埠啟動
nohup openviking-server --port 1934 > ~/.openviking/log/openviking-server.log 2>&1 &
```

#### 問題：API Key 錯誤

**排查：**
```bash
# 檢查配置中的模型提供方以及 API Key 是否已設定
python3 -c '
import json, os
cfg = json.load(open(os.path.expanduser("~/.openviking/ov.conf")))
print("Embedding provider:", cfg.get("embedding", {}).get("dense", {}).get("provider"))
print("VLM provider:", cfg.get("vlm", {}).get("provider"))
print("API keys set:", bool(cfg.get("embedding", {}).get("dense", {}).get("api_key")), bool(cfg.get("vlm", {}).get("api_key")))
'
```

**處理：** 核對 API Key 是否正確、是否具備所需許可權、是否已過期，並檢查服務到模型提供方介面的網路連通性。

## 前置條件

- 已安裝 Python 3.10 或更高版本
- 可使用 uv 包管理器
- 有足夠的磁碟空間儲存工作區和日誌
- 已配置嵌入模型和視覺語言模型（VLM）的 API Key
- 如使用雲端模型，可通過網路訪問模型提供方
