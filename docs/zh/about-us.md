---
description: 瞭解 OpenViking 團隊背景、學術合作、開源治理結構與社群交流渠道。
sidebar: false
---

# 關於我們

## 專案概述

OpenViking 是面向 AI Agent 的開源上下文資料庫，由字節跳動火山引擎 Viking 團隊發起並維護。它將資料、記憶、技能和規則組織為可瀏覽、可檢索的檔案，供 Agent 按需讀取。

[在 GitHub 查看 OpenViking](https://github.com/volcengine/OpenViking)

## 團隊背景

Viking 團隊長期研發向量檢索、知識庫與記憶管理產品，覆蓋分散式系統、機器學習、資料工程和 AI 演算法等領域。OpenViking 將這些生產級上下文工程經驗沉澱為開源上下文資料庫，與社群共同演進。

核心工作圍繞三個相互關聯的問題展開：從非結構化內容中提取可檢索結構、在海量候選中精準定位上下文，以及沉澱互動經驗服務後續任務。OpenViking 通過[上下文提取](concepts/extraction.md)與[檢索機制](concepts/retrieval.md)解決這些問題。

### 發展歷程與里程碑

| 時間階段 | 里程碑事件 | 技術與生態進展 |
| --- | --- | --- |
| **2019–2023** | VikingDB 在字節跳動內部大規模應用 | 支撐多個核心產品的非結構化檢索，沉澱大規模向量索引與混合檢索工程經驗 |
| **2024** | 釋出 VikingDB、Viking 知識庫與 Viking 記憶庫 | 上線火山引擎公有云，支撐企業級 AI 應用落地 |
| **2025** | 擴充套件至 AI 搜尋與知識助手等上層應用 | 驗證從底層基礎設施到上層應用的端到端上下文工程閉環 |
| **2025 年末** | 開源 [MineContext](https://github.com/volcengine/MineContext) | 探索主動式個人上下文工程模式，積累開源社群運營經驗 |
| **2026 年初** | 開源 OpenViking | 釋出面向 AI Agent 的檔案系統範式上下文資料庫架構 |

### 學術合作

OpenViking 自啟動起便與高校和研究機構合作，共同探索面向 AI Agent 的上下文資料庫設計與工程實踐。誠摯感謝以下學者的指導與貢獻：

- 中國人民大學資訊學院副教授孫亞輝老師
- 浙江大學軟體學院教授高雲君老師，研究員朱軼凡、葛叢叢老師
- 上海交通大學人工智慧學院副教授、無問芯穹聯合創始人兼首席科學家戴國浩老師

### 研究論文

以下論文來自上述合作，其中部分核心機制已整合到 OpenViking：

- **VikingMem: A Memory Base Management System for Stateful LLM-based Applications**<br>
  Jiajie Fu, Junwen Chen, Mengzhao Wang, Aoxiang He, Maojia Sheng, Xiangyu Ke, Yifan Zhu, and Yunjun Gao. arXiv:2605.29640, 2026。已在 VLDB 2026 發表並作報告。<br>
  以事件驅動長期記憶的提取、更新與整合，服務有狀態 Agent。[arXiv](https://arxiv.org/abs/2605.29640) · [PDF](https://arxiv.org/pdf/2605.29640)
- **Directory-Aware Query and Maintenance in Vector Databases**<br>
  Mengzhao Wang, Zheng Gong, Jingpei Hu, Jiajie Fu, Maojia Sheng, Junwen Chen, and Yifan Zhu. arXiv:2606.16903, 2026。已被 ICDE 錄用。<br>
  提出目錄範圍檢索的形式化理論與 TrieHI 索引設計，在向量排序前先圈定目標目錄。[arXiv](https://arxiv.org/abs/2606.16903) · [PDF](https://arxiv.org/pdf/2606.16903)
- **VikingRAG: Accurate and Token-efficient Retrieval-augmented Generation over Structured Documents**<br>
  Peiyuan Gao, Gaoyuan Zhang, Haojie Qin, Yahui Sun, Qianyi Zhang, Yunhao Zhang, Zeyu Wang, and Wei Lu. arXiv:2609.11390, 2026。投稿中。<br>
  將語義檢索與文件結構結合，在證據不足時按需展開相關目錄片段。[arXiv](https://arxiv.org/abs/2609.11390) · [PDF](https://arxiv.org/pdf/2609.11390)

## 開源治理

專案圍繞上下文儲存與檢索、Agent 整合和部署運維持續迭代。已釋出版本與更新日誌請見 [GitHub Releases](https://github.com/volcengine/OpenViking/releases)。

開源治理委員會負責技術路線、版本與功能優先順序、架構與相容性評審、工程規範及生態整合。現任成員：

- Maojia Sheng（[@MaojiaSheng](https://github.com/MaojiaSheng)）
- Haojie Qin（[@qin-ctx](https://github.com/qin-ctx)）
- Jiahui Zhou（[@zhoujh01](https://github.com/zhoujh01)）
- Zhiheng Liu（[@ZaynJarvis](https://github.com/ZaynJarvis)）

符合條件的社群貢獻者可通過後續提名與選舉程式加入委員會。模組負責人與活躍評審者見[貢獻指南](https://github.com/volcengine/OpenViking/blob/main/docs/repository/CONTRIBUTING_CN.md)。

功能建議和問題在 [GitHub Issues](https://github.com/volcengine/OpenViking/issues) 跟蹤，程式碼與文件變更通過 Pull Request 評審。涉及公開介面、持久化、許可權邊界或跨模組架構的改動，請先說明當前行為、目標行為、請求或配置示例及相容性影響，再開始實現。

## 社群參與

### 加入社群

<a id="wechat-group"></a>

#### 微信群

掃描二維碼新增小助手，備註“OpenViking”，申請加入交流群：

![微信掃碼加群](/wechat-group-qrcode.png)

也可以加入 [Discord](https://discord.com/invite/eHvx8E9XF3)，或在 [X](https://x.com/openvikingai) 關注專案動態。

### 參與方式

- **報告問題或提建議**：在 [GitHub Issues](https://github.com/volcengine/OpenViking/issues) 提供場景、版本和復現步驟。
- **貢獻程式碼或文件**：閱讀[貢獻指南](https://github.com/volcengine/OpenViking/blob/main/docs/repository/CONTRIBUTING_CN.md)，提交實現、測試、文件或翻譯。
- **開發整合外掛**：參考[外掛開發指南](agents/plugin-development.md)為 Agent 工具或框架接入 OpenViking。
- **分享實踐**：在 [GitHub Discussions](https://github.com/volcengine/OpenViking/discussions) 或社群群分享案例、排障經驗並協助其他使用者。

希望開展技術合作或生態整合的研究機構與企業，可在 [GitHub Discussions](https://github.com/volcengine/OpenViking/discussions) 發起討論，或通過微信群聯絡團隊。
