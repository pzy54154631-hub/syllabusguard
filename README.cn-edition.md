# 学脉 · SyllabusGuard 国内专门版（CN Edition）部署与使用指南

> **双版本清晰隔离**：
> - **🇨🇳 国内专门版（`SYLLABUSGUARD_EDITION=cn`）**：面向中国高校本科/研究生/期末突击/考研场景，去除无关海外合规冗余栏，国产模型直连零墙，内置清华/阿里云镜像部署。
> - **🌐 国际版（`SYLLABUSGUARD_EDITION=global`）**：面向海外高校场景（含英文课程大纲 AI 合规参考监视器与双语桥接），使用 `Dockerfile` / `docker-compose.yml`。

![课前10分钟预习与扫描原页核验实机截图](./docs/screenshots/preclass-preview-math.png)

## 国内专门版解决的 9 大真实学习痛点

1. **📖 课前 10 分钟防掉线预习（双页码校准 + 扫描原页对照 + 交互式 $\varepsilon$-$N$ 滑块 + `preview_gap` 闭环）**
   - 自动识别带书签扫描教材的封面/目录偏移（如《数学分析》纸书 p.4-5 自动对应 PDF p.15-16），左屏直看**教材扫描原页图片**、右屏呈现 3 张精炼预习卡（生活直觉 + KaTeX 正式定义/符号词典 + 3 道反例与证明拆步体检）。
   - 预习时卡壳的步骤自动沉淀为 `preview_gap` 写入个人档案，课后点一键按钮即可直接带着预习盲区进入苏格拉底答疑。
2. **国内直连零墙 + DeepSeek-R1 思维链原生适配**
   - 默认厂商顺序：**DeepSeek-R1/V3 → 通义千问 Qwen → 智谱 GLM（含免费 `glm-4-flash` / `glm-4v-flash`）→ 豆包火山方舟 → Kimi → 硅基流动 → 本机 Ollama**。
   - 自动渲染 DeepSeek-R1 `reasoning_content` / `<think>` 可折叠 KaTeX 推理卡片，长生成超时延长至 55s 防截断。
3. **发题图提问「先转标准 LaTeX → 再问 DeepSeek/任意模型」**
   - 支持 **`📷 传题图`** / 拖拽 / **`Ctrl+V` 贴截图**，自动校正手机拍照 EXIF 旋转并压缩，自动跳过不支持识图的模型，用本机 RapidOCR 或视觉模型先转标准 LaTeX 再发给所选推理模型。
4. **🔒 严守资料防幻觉 + 可点击原文溯源 + 🎯 严厉考官踩点抽考**
   - 对话顶部可一键勾选 **🔒 严守上传资料（防幻觉）** 与切换 **🎯 严厉考官踩点抽考**（按得分点/漏前提严查，拒绝“开水煮白菜”废话）；AI 回复下方每条 **`📚 引用资料`** 均可点击弹窗直看原文摘录。
5. **微信/超星/雨课堂全格式自动拆库 + 扫描教材按页即点即 OCR**
   - 原生支持 **Word/WPS (`.docx`)**、**PPT (`.pptx`)**、**250 MB / 1200 页扫描版带书签教材 PDF**、**黑板/题图照片**与 **ZIP**；扫描教材点 **`查看原文`** 可按页即点即 OCR 提取正文公式永久入库。
6. **📷 拍错题一键入库（拒绝手抄 10 分钟）**
   - 在错题本直接上传作业本/雨课堂错题照片，自动去红笔与乱涂杂迹、还原干净 LaTeX 原题并结构化写入知识点、错因与订正思路。
7. **艾宾浩斯遗忘曲线错题本 + 变式重做卷**
   - 自动按 **1 / 3 / 7 / 14 天** 排期并提醒 **🔔 今日到期复盘**；一键 **`🎯 针对错题生成变式小测`**。
8. **🃏 一键导出 Anki 原生公式闪卡 (`.tsv`)**
   - 自动将错题、Mock 小测与笔记核心要点转为 Anki 原生 MathJax 格式（`\(...\)` / `\[...\]`）与 UTF-8 BOM TSV，打开 Anki → 文件 → 导入 零乱码直接刷卡。
9. **🔥 期末倒计时冲刺计划 + 本地 `xelatex` 秒级编译可打印 A4 PDF**
   - 输入考试名称与剩余天数生成每日排期 + 考前公式速背卡，本机 MiKTeX / TeX Live ~1 秒一键编译可打印 A4 中文+公式 PDF；Docker 构建支持 `--build-arg INSTALL_TEX=true` 可选内置 XeLaTeX。

## 一键部署方式

### 方式一：国内镜像 Docker（零 GPU、零代理、推荐服务器/本机长期运行）
```bash
cp .env.cn.example .env.cn   # 可选：填写国内 API Key（不填也能纯离线 CPU 运行）
docker compose -f docker-compose.cn.yml up -d --build
# 浏览器打开 http://127.0.0.1:8002/
```

### 方式二：Windows 本机一键启动
```powershell
.\start_cn.ps1
# 指定自定义端口（如 8008）：
.\start_cn.ps1 -Port 8008
```

### 方式三：Python CLI 直接启动
```bash
pip install -e ".[ocr]" -i https://pypi.tuna.tsinghua.edu.cn/simple
syllabusguard serve --edition cn --port 8002
```
