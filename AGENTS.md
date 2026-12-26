# AGENTS.md — 项目交接与开发指南

本文档用于帮助后续接管本项目的 AI Agent 或开发者快速理解项目架构、已解决的技术坑点以及后续优化方向。

---

## 1. 项目概述

- **项目名称**：企业信用多源信息自动化查询与网页截图存档工具（当前版本：`v1.1`）
- **版本备份**：同级目录 `../credit_check_tool_v1.0/` 保存了 `v1.0` 稳定版完整核心文件备份，修改异常时可直接回退。
- **运行环境**：Windows 个人本机（Python 3.13 + Playwright，调用本机标准路径安装的 Google Chrome 110+ / 回退 Microsoft Edge）
- **核心流程**：读取 `企业名单.txt` -> 逐家企业依次查询 3 或 4 个政务网站 -> 人工协同完成验证码并自动检测结果渲染 -> 保存 2.0x Retina 高清截图至 `查询结果_YYYY-MM-DD/` -> 生成 Markdown 汇总报告。

---

## 2. 目录结构

```text
credit_check_tool/
├── run_credit_check.py       # 核心主程序（Playwright 自动化 + 人工协同 + 截图归档）
├── config.json               # 配置文件（税收查询源切换、延时、浏览器通道、视口与缩放）
├── 企业名单.txt               # 待查询企业名单模板（每行一个企业全称，# 开头为注释）
├── 启动企业信用查询.bat       # Windows 双击启动脚本（必须保持 GBK/ANSI 编码！）
├── requirements.txt          # Python 依赖（playwright>=1.40.0）
├── README.md                 # 用户使用说明书
└── AGENTS.md                  # 本文件（Agent 交接指南）
```

---

## 3. 核心技术细节与已踩坑点（重要！修改前必读）

### 3.1 浏览器启动与反爬策略
- **通道选择**：优先使用 `channel="chrome"`（政务网兼容性显著优于 Edge），异常时自动回退 `channel="msedge"`。
- **必须保留的启动参数**：
  - `ignore_default_args=["--enable-automation"]` + `--disable-blink-features=AutomationControlled`：去除受控横幅并隐藏 `navigator.webdriver`。
  - `--allow-running-insecure-content` + `--ignore-certificate-errors`：**极其关键**，执行网会从 HTTP 301 跳转 HTTPS 但内嵌 HTTP 资源，缺少此参数会导致页面白屏。
- **绝对禁止的操作**：
  - **禁止**使用 `page.add_init_script("delete Object.getPrototypeOf(navigator).webdriver")` 或任何 `Object.defineProperty(navigator, ...)` 原型链篡改！中国执行信息公开网接入了**瑞数（Ruishu）动态安全脚本**，会检测原型链篡改并直接阻断 `getPersonList` / `getUnitList` 接口与验证码弹窗。
  - **禁止**硬编码假 `User-Agent`（会导致 Client-Hints 与 UA 版本不一致被 WAF 拦截）。

### 3.2 各目标网站特性与当前状态

| 步骤 | 网站 | URL | 关键定位与交互 | 截图策略 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **中国政府采购网** | `https://www.ccgp.gov.cn/search/cr/` | 使用 `wait_until="domcontentloaded"`（**不要改为 `load`**，外部统计资源会阻塞超时）。依赖 `smart_fill_input` 跨 Frame + JS 扫描自动填入。 | 视口截图（`full_page=False`），一屏即可包含顶部 Logo 与结果。 |
| 2 | **中国执行信息公开网** | `http://zxgk.court.gov.cn/shixin/` | 输入框 `#pName`，查询按钮为**红色** `button.btn-zxgk`（`rgb(228, 57, 60)`）。点击后弹出天爱滑动拼图（`#tianai-captcha-parent`）。 | 整页截图（`force_full_page=True`），截图前 `window.scrollTo(0, 0)` 确保保留顶部官网 Logo。 |
| 3 | **信用山东** / **信用中国**（v1.1 支持单选或 `both` 顺序双查） | 见代码 | 由 `get_tax_sources(config)` 解析 `tax_source`（支持 `"shandong"`、`"creditchina"`、`"both"` 或列表）。信用山东输入框 `#kw`，查询按钮 `#submit_btn`（已验证稳定）；信用中国专项查询输入框 `#taxCheck .searchBox input`（避开顶部全站搜索 `#search_input`），查询按钮 `<span class="infoCheckBtn">查 询</span>`，验证码弹窗 `.vcodepop`（`#vcode`），结果容器 `#taxCheck .jingqueresult-box`。 | 整页截图（`force_full_page=True`），截图前 `window.scrollTo(0, 0)` 确保保留顶部官网 Logo。 |

### 3.3 协同等待与频控设计
- **验证码人工协同与结果自动监听**：
  - 执行信息公开网：程序自动监听 `/gkw/sx/searchSX` 接口及 `#result-block` / `#tbody-result` DOM 渲染状态，且确认 `#tianai-captcha-parent` 弹窗消失后，自动放行截图，**无需切回 CMD 按回车**；
  - 信用山东/信用中国：程序监听 `genCaptcha.phtml` 及页面验证码浮层（`.layui-layer`、`.vcodepop`、`canvas` 等）存在状态；信用中国额外监听 `#taxCheck .jingqueresult-box` 变为可见后才自动截图。同时内置 **2.0 秒连续稳定防抖** 与 `genCaptcha` 二次刷新保护，防止输错验证码后重弹新弹窗的间隙误判提前截图；
  - 若超过 30 秒未检测到结果，自动回退 `input()` 人工回车保底。
- **频控冷却**：同一家企业的三个不同网站之间**无等待间隔**（不同域名无同站频控压力）；仅在**不同企业批次之间**保留 `comp_delay` 随机冷却。

### 3.4 Windows 批处理编码陷阱
- `启动企业信用查询.bat` **必须保存为 GBK / ANSI（CP936）编码**。若保存为 UTF-8，Windows CMD 解析中文字符字节时会与 `%`、`&` 等控制符冲突，导致命令被截断报错。

### 3.5 网络环境要求
- 政务网部署了网宿等 WAF，境外 IP 会直接返回 `403 Forbidden`，运行前需关闭全局 VPN 或将政务网设为直连。

---

## 4. 后续可优化提升方向

1. **成果物导出增强**：
   - 可增加自动将同一家企业的 3~4 张截图合并生成 PDF 或 Word 信用核查报告的功能，方便直接归档或打印提交。
2. **断点续查与单站失败重试**：
   - 批量查询多家企业时，可根据当日 `查询结果_YYYY-MM-DD/` 目录下已生成的有效截图自动跳过已完成项（断点续查），并对偶发的网络超时/加载异常站点增加自动重试机制。
3. **绿色便携化打包**：
   - 使用 Windows Embeddable Python + 预装 Playwright 依赖打包到程序自身目录（仅需约 150~185MB 额外空间），实现拷贝到其他电脑后免装 Python 环境直接双击运行。
4. **临时浏览器配置目录清理**：
   - 定期自动清理 `%TEMP%\credit_profile_*` 历史临时目录，避免长期使用后本地磁盘缓存持续累积。
