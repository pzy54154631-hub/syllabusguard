# 学脉 · SyllabusGuard 国内专门版（CN Edition）

> **双版本清晰隔离**：
> - **国际版（`SYLLABUSGUARD_EDITION=global`，默认端口 `8001` / `8000`）**：面向海外高校场景（含英文课程大纲政策监控与双语教学桥接），使用 `Dockerfile` / `docker-compose.yml`。
> - **国内专门版（`SYLLABUSGUARD_EDITION=cn`，默认端口 `8002`）**：面向中国高校本科/研究生/期末突击/考研场景，去除无关海外合规冗余界面，国内大模型直连零墙，内置清华/阿里云镜像部署，并围绕真实国内学习痛点深度优化。

## 国内专门版核心痛点解决

1. **国内直连零墙模型矩阵 + 免费组合推荐**
   - 厂商默认排序全面国产优先：**DeepSeek-R1/V3**、**通义千问 Qwen (百炼)**、**智谱 GLM（含免费 `glm-4-flash` / `glm-4v-flash`）**、**豆包 / 火山方舟**、**Kimi**、**硅基流动**、**本机 Ollama**。
   - 完整支持 **DeepSeek-R1 `reasoning_content` / `<think>` 深度思考链**，在网页中以可折叠 KaTeX 推理卡片呈现，不破坏 JSON 出题与排版。
2. **发照片提问「先转标准 LaTeX → 再问任意模型」**
   - 支持 **`📷 传题图`** / 拖拽 / **`Ctrl+V` 贴截图**，自动校正手机拍照 EXIF 旋转并缩放。
   - 自动跳过不支持识图的 DeepSeek/Kimi，用本机 CPU RapidOCR 或视觉模型先转成规范 LaTeX，再送入 DeepSeek-R1/V3 或任意模型辅导，既准又快。
3. **微信/超星/雨课堂全格式资料整理**
   - 支持 **Word/WPS (`.docx`)**、**PPT (`.pptx`)**、**250 MB / 1200 页扫描版带书签教材 PDF**（如《华东师大数学分析》按真实书签自动拆章）、**拍照板书 (`.png/.jpg/.webp`)** 与 **ZIP 压缩包**。
   - 扫描版教材支持在 `查看原文` 内**按页即点即 OCR 提取正文与公式**，永久丰富本章检索索引。
4. **艾宾浩斯遗忘曲线错题本 + 定向变式重做**
   - 自动追踪 **1 / 3 / 7 / 14 天** 遗忘周期，标注 **🔔 今日到期复盘** 错题；支持一键 **`🎯 针对错题生成变式小测`** 与 **`🖨️ 导出错题本 A4 PDF`**。
5. **🔥 期末倒计时冲刺计划 + 一键编译可打印 A4 速背卡 PDF**
   - 输入考试名称与剩余天数，整合全部章节、老师重点与到期错题生成每日排期 + 考前公式速背卡，并支持本地 `xelatex (SimSun)` ~1 秒一键编译可打印 A4 中文+公式 PDF。

## 快速启动

### 方式一：一键 Docker（内置清华 PyPI + 阿里云 APT 镜像，零 GPU）
```bash
cp .env.cn.example .env.cn   # 可选：填入 DeepSeek / 智谱 / 通义千问 Key（不填也可纯离线用）
docker compose -f docker-compose.cn.yml up -d --build
# 浏览器打开 http://127.0.0.1:8002/
```

### 方式二：Windows 本地一键启动
```powershell
.\start_cn.ps1
# 或通过 CLI：
syllabusguard serve --edition cn --port 8002
```
