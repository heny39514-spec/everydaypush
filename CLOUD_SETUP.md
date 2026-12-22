# 电子信息前沿日报 — GitHub Actions 云端定时配置指南

通过 GitHub Actions 云端定时运行，**即使你的电脑关机、休眠或断网**，每天北京时间 **07:40** 也会自动在云端抓取最新论文与行业资讯，由 Gemini 大模型深度总结并排版生成中文 PDF，**08:00 前**自动推送到仓库的 `daily_reports/` 目录并发送到你的邮箱。

---

## 第一步：将本项目推送到 GitHub 仓库

在 `e:\everyday` 目录下执行（将 `<你的GitHub用户名>` 和 `<仓库名>` 替换为实际值）：

```powershell
cd e:\everyday
git init
git add .
git commit -m "feat: add cloud daily EI frontier PDF digest workflow"
git branch -M main
git remote add origin https://github.com/<你的GitHub用户名>/<仓库名>.git
git push -u origin main
```

---

## 第二步：在 GitHub 仓库配置 Secrets

打开你的 GitHub 仓库页面 → **Settings** → **Secrets and variables** → **Actions** → 点击 **New repository secret**，依次添加：

### 1. 大模型密钥（必填）
| Secret 名称 | 说明 | 获取方式 |
| --- | --- | --- |
| `GEMINI_API_KEY` | Google Gemini API Key | 前往 [Google AI Studio](https://aistudio.google.com/apikey) 免费创建 |

> 可选：如需切换模型，可在 **Variables** 标签页添加 `GEMINI_MODEL`（默认 `gemini-2.5-flash`）。

### 2. 自动邮件推送（如需每天发 PDF 到邮箱，填写以下 5 项）
| Secret 名称 | 示例（QQ 邮箱） | 示例（163 邮箱） | 示例（Gmail） |
| --- | --- | --- | --- |
| `SMTP_HOST` | `smtp.qq.com` | `smtp.163.com` | `smtp.gmail.com` |
| `SMTP_PORT` | `465` | `465` | `465` |
| `SMTP_USER` | `你的QQ号@qq.com` | `你的账号@163.com` | `你的账号@gmail.com` |
| `SMTP_PASS` | QQ 邮箱 **授权码**（非登录密码） | 163 邮箱 **授权码** | Google **应用专用密码** |
| `MAIL_TO` | 接收邮箱（可与 `SMTP_USER` 相同） | 接收邮箱 | 接收邮箱 |

> 如果暂不配置上述 SMTP 项，云端任务依然会正常生成并提交 PDF 到 GitHub 仓库，自动跳过发信步骤。

---

## 第三步：手动试跑验证

1. 打开仓库的 **Actions** 标签页；
2. 点击左侧的 **Daily Electronic Information Digest**；
3. 点击右上角 **Run workflow** → **Run workflow** 立即触发一次测试运行；
4. 约 2–3 分钟后运行变绿：
   - 仓库的 `daily_reports/` 目录下会出现当天的 `电子信息前沿简报_YYYY-MM-DD.pdf`；
   - 你的邮箱会收到附带该 PDF 的邮件。

之后无需任何人工干预，每天北京时间 **07:40** 会自动触发，**08:00 前**准时送达。本地想同步最新 PDF 时只需在 `e:\everyday` 执行 `git pull` 即可。
