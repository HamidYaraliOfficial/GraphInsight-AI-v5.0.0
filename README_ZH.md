<div align="center">

<img src="assets/logo/logo.png" width="120" alt="GraphInsight AI logo"/>

# GraphInsight AI · v5.0.0

**Scientific chart digitisation & analysis · استخراج و تحلیل علمی نمودار · 科学图表数字化与分析**

[![GitHub](https://img.shields.io/badge/GitHub-HamidYaraliOfficial-181717?logo=github)](https://github.com/HamidYaraliOfficial)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-hamidyaraliofficial-0A66C2?logo=linkedin)](https://www.linkedin.com/in/hamidyaraliofficial/)
![Python](https://img.shields.io/badge/Python-3.10–3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)
![i18n](https://img.shields.io/badge/UI-فارسی%20·%20English%20·%20中文-7C3AED)

**Author / سازنده / 作者: Hamid Yarali — حمید یارعلی**

[English](README.md) · [فارسی](README_FA.md) · [中文](README_ZH.md)

</div>

# GraphInsight AI — 中文说明

GraphInsight AI 可将科学、工程、统计与实验图表的**图像**转换为可用于研究的**数值数据**、方程、统计分析和科学报告。全部处理在本地完成，无需付费 API。

## 主要功能
| 模块 | 内容 |
|---|---|
| 图像输入 | PNG、JPG、TIFF、BMP、WEBP、SVG、PDF（选择页面、矢量路径、多文件） |
| 预处理 | 去噪、对比度、亮度、纠偏、旋转、放大、去背景、裁剪 |
| 结构识别 | 绘图区、坐标轴、网格、刻度、多面板、第二 Y 轴、图例 |
| 坐标轴数字读取（5 种方法） | 内置识别（无需安装）、Tesseract、EasyOCR、仅刻度几何、手动输入 |
| 校准 | 线性 / log10 / log2 / ln，≥3 个刻度交叉验证 |
| 曲线分离与数字化 | CIE-Lab 颜色聚类、中心线追踪、自适应/均匀/密集/标记采样 |
| 数学分析 | 13 种模型 + 样条 + 分段线性 + 自定义模型；R²、RMSE、AICc、BIC、交叉验证；多种模型选择准则 |
| 微积分 | 导数（中心差分 / Savitzky–Golay / 样条）、积分（梯形 / 辛普森）、拐点、曲线间面积 |
| 统计 | 描述统计、Pearson / Spearman / Kendall、曲线比较、交点、排名 |
| 逐曲线分析 | 每条曲线独立的指标、图表、报告和 CSV |
| 导出 | Excel（实时公式与图表）、Word、PDF、CSV、JSON、TXT、PNG、SVG、ZIP |
| 界面 | 波斯语（RTL）/ 英语 / 中文（LTR），浅色/深色主题 |

## 截图
| 中文 | 深色模式 |
|---|---|
| ![](docs/images/overview_zh.png) | ![](docs/images/overview_dark_en.png) |

## 安装与运行
**Windows：** 安装 Python 3.11（勾选 *Add to PATH*）→ 双击 `install.bat` → 双击 `run.bat` → 打开 http://127.0.0.1:8501

**Linux / macOS：**
```bash
chmod +x install.sh run.sh
./install.sh
./run.sh
```
在侧边栏选择 **🌐 语言 → 中文**。

## 使用流程
1. **新建分析**：拖放图像，选择数字读取方法，点击“开始自动分析”。
2. **图像处理**：检查自动校准；如有需要，用其他方法重新读取或手动输入刻度值。
3. **数字化**：重命名、编辑、添加或删除点，按颜色添加序列，撤销/重做。
4. **逐曲线分析 / 数学分析 / 统计分析**：选择模型准则和求导方法。
5. **报告**：导出 Excel、Word、PDF、CSV、JSON 或完整 ZIP。

## 测试
```bash
venv/bin/python -m pytest
```

## 科学局限
* 从栅格线条采样的点是对绘制曲线的重建，并非原始测量值。
* 拟合方程仅为提取范围内的经验近似，不代表物理定律。
* 被遮挡或重叠的部分无法恢复，会以警告形式报告。
* 图像中不存在的标题或单位记为“未知”，绝不猜测。

---
<div align="center">© 2026 <b>Hamid Yarali（哈米德·亚拉利）</b> · <a href="https://github.com/HamidYaraliOfficial">GitHub</a> · <a href="https://www.linkedin.com/in/hamidyaraliofficial/">LinkedIn</a></div>


## 5.0.0 新功能：多源导入、合并报告与智能提取

* **多源导入**：同时提供图像、PDF 论文和 Word 文件。自动检测嵌入图形是否像图表，提取后以论文名和图标题命名。
* **合并报告**：选择任意数量的项目，生成包含所有项目的单一 Excel/Word/PDF/CSV/JSON/ZIP。
* **智能提取**：提供论文，用自己的话描述要查找的信息（指标、算法、材料属性、局限性等）。
  - 本地模式/同义词方法（默认，无需下载）。
  - 本地离线语言模型（运行 `tools/download_llm_model.sh` 一次下载约 600MB 的开源模型，然后
    `pip install llama-cpp-python`，完全离线运行，无需 API 密钥）。
