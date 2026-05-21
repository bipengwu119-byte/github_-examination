import re

import pandas as pd
import plotly.express as px
import streamlit as st
from github import Github
from github.GithubException import (
    GithubException,
    BadCredentialsException,
    RateLimitExceededException,
    UnknownObjectException,
)

# ---------- page config ----------
st.set_page_config(
    page_title="GitHub 仓库开源体检诊断系统",
    page_icon="📊",
    layout="wide",
)

# ---------- sidebar: BYOK ----------
with st.sidebar:
    st.header("🔑 BYOK 密钥配置")
    gh_token = st.text_input(
        "GitHub Token",
        type="password",
        help="用于提高 API 限流额度，不填则使用未认证模式（60 次/小时）",
    )
    gemini_key = st.text_input(
        "Gemini API Key",
        type="password",
        help="预留，后续用于 AI 诊断分析",
    )
    st.divider()
    st.caption("Token 仅用于当前会话，不会被持久化存储。")


# ---------- helpers ----------
def extract_repo(url: str) -> tuple[str, str] | None:
    """从 GitHub URL 中精确提取 owner 和 repo name。"""
    m = re.search(
        r"github\.com[:/]([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+?)(?:\.git)?(?:/.*)?$",
        url.strip(),
    )
    if m:
        return m.group(1), m.group(2)
    return None


# ---------- main page ----------
st.title("📦 GitHub 仓库开源体检诊断系统")
st.markdown("输入公开 GitHub 仓库地址，快速查看核心健康指标。")

repo_url = st.text_input(
    "仓库 URL",
    placeholder="https://github.com/owner/repo",
    label_visibility="collapsed",
)

if repo_url:
    parsed = extract_repo(repo_url)
    if not parsed:
        st.error("❌ 无法解析 URL，请确认格式正确，例如：https://github.com/owner/repo")
        st.stop()

    owner, repo_name = parsed

    with st.spinner(f"正在抓取 {owner}/{repo_name} 的仓库数据……"):
        try:
            g = Github(gh_token) if gh_token else Github()
            repo = g.get_repo(f"{owner}/{repo_name}")
        except BadCredentialsException:
            st.error("🔒 GitHub Token 无效，请检查后重试。")
            st.stop()
        except RateLimitExceededException:
            msg = "⛔ API 限流已达上限（403）。"
            if not gh_token:
                msg += " 请在左侧边栏配置 GitHub Token 以提升额度。"
            st.error(msg)
            st.stop()
        except UnknownObjectException:
            st.error(f"❌ 仓库 {owner}/{repo_name} 不存在（404）。")
            st.stop()
        except GithubException as e:
            st.error(
                f"❌ GitHub API 返回异常（HTTP {e.status}）："
                f"{e.data.get('message', str(e))}"
            )
            st.stop()
        except Exception as e:
            st.error(f"❌ 发生未知错误：{e}")
            st.stop()

    # ---------- core metrics ----------
    license_name = repo.license.name if repo.license and repo.license.name else "无"
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("⭐ Stars", f"{repo.stargazers_count:,}")
    with col2:
        st.metric("⑂ Forks", f"{repo.forks_count:,}")
    with col3:
        st.metric("⚠️ Open Issues", f"{repo.open_issues_count:,}")
    with col4:
        st.metric("📜 License", license_name)

    # ---------- language donut + timeline ----------
    st.subheader("📊 语言分布与项目时间线")

    lang_col, time_col = st.columns(2, gap="medium")

    with lang_col:
        st.markdown("**编程语言分布**")
        lang_data = repo.get_languages()
        if lang_data:
            total_bytes = sum(lang_data.values())
            df = pd.DataFrame(
                [
                    {"language": lang, "bytes": b}
                    for lang, b in lang_data.items()
                ]
            )
            df["percentage"] = (df["bytes"] / total_bytes * 100).round(2)

            # 过滤占比 < 1% 的语言归为"其他"
            main = df[df["percentage"] >= 1].copy()
            others_pct = df[df["percentage"] < 1]["percentage"].sum()
            if others_pct > 0:
                main = pd.concat(
                    [
                        main,
                        pd.DataFrame(
                            [{"language": "其他", "bytes": 0, "percentage": round(others_pct, 2)}]
                        ),
                    ],
                    ignore_index=True,
                )

            fig = px.pie(
                main,
                names="language",
                values="percentage",
                hole=0.5,
                color_discrete_sequence=px.colors.qualitative.Set3,
            )
            fig.update_traces(
                textposition="outside",
                textinfo="percent+label",
                marker=dict(line=dict(color="rgba(0,0,0,0)", width=0)),
            )
            fig.update_layout(
                showlegend=False,
                margin=dict(l=0, r=0, t=0, b=0),
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("未检测到编程语言数据。")

    with time_col:
        st.markdown("**项目生命周期时间线**")
        rows = [
            ("📅 **创建时间**", repo.created_at),
            ("🔄 **最后更新**", repo.updated_at),
            ("📤 **最后推送**", repo.pushed_at),
        ]
        md = "| 事件 | 时间 | 距今天数 |\n| --- | --- | --- |\n"
        now = pd.Timestamp.now()
        for label, dt in rows:
            if dt:
                dt_naive = dt.replace(tzinfo=None)
                days_ago = (now - pd.Timestamp(dt_naive)).days
                md += f"| {label} | {dt_naive.strftime('%Y-%m-%d %H:%M')} | {days_ago} 天前 |\n"
            else:
                md += f"| {label} | 无 | — |\n"

        # 额外辅助指标
        age_days = (now - pd.Timestamp(repo.created_at.replace(tzinfo=None))).days
        md += f"\n**项目总年龄**：{age_days} 天（约 {age_days // 365} 年 {age_days % 365} 天）\n\n"

        if repo.updated_at:
            last_push = (repo.pushed_at or repo.updated_at).replace(tzinfo=None)
            idle_days = (now - pd.Timestamp(last_push)).days
            if idle_days > 180:
                md += f"⚠️ 仓库已闲置 **{idle_days}** 天（超过 6 个月），可能处于低维护状态。"
            elif idle_days > 30:
                md += f"📌 仓库已闲置 **{idle_days}** 天，注意关注活跃度。"
            else:
                md += f"✅ 仓库活跃，最近 {idle_days} 天内有更新。"

        st.markdown(md)

    # ---------- basic info ----------
    st.subheader("📋 基本信息")
    info_col1, info_col2 = st.columns(2)
    with info_col1:
        st.write("**描述**", repo.description or "无")
        st.write("**默认分支**", repo.default_branch)
        st.write("**是否为 Fork**", "是" if repo.fork else "否")
    with info_col2:
        st.write("**创建时间**", repo.created_at.strftime("%Y-%m-%d %H:%M"))
        st.write("**最后推送**", repo.pushed_at.strftime("%Y-%m-%d %H:%M") if repo.pushed_at else "无")
        st.write("**主页**", f"[{repo.homepage}]({repo.homepage})" if repo.homepage else "无")

    st.caption(
        f"仓库 ID：`{repo.id}`  |  语言：`{repo.language or '未识别'}`"
    )

    # ---------- raw data expander ----------
    with st.expander("📄 原始仓库信息（JSON）"):
        st.json(
            {
                "id": repo.id,
                "full_name": repo.full_name,
                "description": repo.description,
                "language": repo.language,
                "default_branch": repo.default_branch,
                "stargazers_count": repo.stargazers_count,
                "forks_count": repo.forks_count,
                "open_issues_count": repo.open_issues_count,
                "license": repo.license.raw_data if repo.license else None,
                "created_at": str(repo.created_at),
                "updated_at": str(repo.updated_at),
                "pushed_at": str(repo.pushed_at) if repo.pushed_at else None,
                "fork": repo.fork,
                "size": repo.size,
                "topics": repo.get_topics(),
                "watchers_count": repo.watchers_count,
            }
        )

    # ---------- expert diagnosis ----------
    st.divider()
    st.subheader("🔬 专家级体检报告")

    if not gemini_key:
        st.info("💡 请在左侧边栏配置 **Gemini API Key** 以启用 AI 诊断分析。")
    else:
        # ---------- fetch README ----------
        with st.spinner("正在获取 README 内容……"):
            try:
                readme_file = repo.get_readme()
                readme_text = readme_file.decoded_content.decode("utf-8", errors="replace")[:3000]
            except Exception:
                readme_text = "（该仓库未提供 README 文件）"

        # ---------- build prompt ----------
        prompt = f"""你是一位资深的开源项目架构师，请对以下 GitHub 仓库进行全面的健康体检诊断。

## 仓库基本指标
- 仓库全称：{repo.full_name}
- Stars：{repo.stargazers_count}
- Forks：{repo.forks_count}
- Open Issues：{repo.open_issues_count}
- License：{license_name}
- 主要语言：{repo.language or "未识别"}
- 描述：{repo.description or "无"}

## README 内容（前 3000 字符）
{readme_text}

---

请输出一份 **Markdown 格式** 的体检报告，必须包含以下 4 个部分，每个部分用二级标题 `##` 分隔：

1. **综合体检得分（1-100分）及状态总结** —— 给出一个量化分数和一句话状态判定（健康 / 亚健康 / 需关注 / 不健康）。
2. **工程优势亮点（至少2点）** —— 从 Star 热度、社区参与、文档完善度、技术选型等角度分析。
3. **核心风险与木桶短板分析** —— 识别 Issue 积压、更新停滞、许可证缺失、单语言依赖等潜在风险。
4. **可落地的优化改进处方** —— 给出 2-3 条具体的、可执行的操作建议。"""

        # ---------- stream Gemini output ----------
        import google.generativeai as genai

        report_placeholder = st.empty()

        try:
            genai.configure(api_key=gemini_key)
            model = genai.GenerativeModel("gemini-1.5-flash")

            def generate():
                for chunk in model.generate_content(prompt, stream=True):
                    try:
                        text = chunk.text
                    except (ValueError, AttributeError):
                        if chunk.candidates and chunk.candidates[0].finish_reason:
                            yield f"\n\n> ⚠️ 内容生成中断，原因：{chunk.candidates[0].finish_reason}"
                        continue
                    if text:
                        yield text

            report_placeholder.write_stream(generate())
        except Exception as e:
            report_placeholder.error(f"❌ AI 诊断调用失败：{e}")

    st.caption("---")

else:
    st.info("👆 在上方输入一个 GitHub 仓库地址开始体检。")
