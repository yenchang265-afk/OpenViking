
按步驟複製以下命令到你的終端，執行即可完成安裝、配置和使用 OpenViking CLI：

### 步驟1：安裝 OpenViking CLI，並進入配置流程：

```bash
npm i -g @openviking/cli && ov config
```


### 步驟2：配置連線

選擇託管服務預設後，嚮導會自動設定 Base URL。

- Base URL：如果嚮導要求填寫地址，請將以下地址複製到終端：
```text
{{OPENVIKING_BASE_URL}}
```
- API Key: 把 API Key 貼上到終端

{{OPENVIKING_API_KEY_BLOCK}}


### 步驟3：配置完成後，可執行以下命令檢視 CLI 用法：

```bash
ov config validate
ov health
ov --help
```
