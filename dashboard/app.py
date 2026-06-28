import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import yaml
import streamlit as st
from datetime import datetime, timedelta, timezone
from db.queries import get_articles, get_stats, init_db
from trends.detector import detect_news_trends, NEWS_TYPES
from trends.tfidf_trends import extract_tfidf_trends
from trends.top_picks import get_top_picks
from trends.audience_profile import reset_profiler
from trends.velocity import compute_velocity, SIGNAL_TERMS

CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"

AUDIENCE_LABELS = {
    "economists":   "Economists",
    "data":         "Data Professionals",
    "international":"International Affairs & Trade",
    "lawyers":      "Lawyers & Policy",
}

AUDIENCE_ICONS = {
    "economists":   "📊",
    "data":         "📈",
    "international":"🌐",
    "lawyers":      "⚖️",
}

SOURCE_TYPE_META = {
    "newsletter":    {"label": "AI Newsletter",       "emoji": "📰"},
    "international": {"label": "International News",  "emoji": "🌐"},
    "analysis":      {"label": "Policy & Analysis",   "emoji": "🔬"},
    "hackernews":    {"label": "Hacker News",          "emoji": "💬"},
}

st.set_page_config(page_title="WTO AI Trends Observatory", page_icon="🔭", layout="wide")
init_db()


def load_config():
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def parse_dt(s):
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    except Exception:
        return None


def fmt_date(s):
    return s[:10] if s else ""


def render_card(art, inline_summary=False):
    meta = SOURCE_TYPE_META.get(art.get("source_type", ""), {})
    st.markdown(
        f"**[{art['title']}]({art['url']})**  \n"
        f"{meta.get('emoji','')} {art['source']} · {meta.get('label','')} · {fmt_date(art.get('published_at'))}"
    )
    if art.get("summary"):
        snippet = art["summary"][:300] + ("…" if len(art["summary"]) > 300 else "")
        if inline_summary:
            st.caption(snippet)
        else:
            with st.expander("Summary"):
                st.write(art["summary"][:500] + ("…" if len(art["summary"]) > 500 else ""))


def render_trend_section(trends, label):
    if not trends:
        st.info(f"Not enough {label} articles to detect trends. Try fetching more data.")
        return
    max_count = trends[0]["count"]
    for trend in trends:
        bar_filled = int((trend["count"] / max_count) * 24)
        bar = "█" * bar_filled + "░" * (24 - bar_filled)
        col1, col2 = st.columns([4, 1])
        with col1:
            with st.expander(f"**{trend['name']}** `{bar}`"):
                for art in trend.get("articles", trend.get("top_articles", [])):
                    render_card(art, inline_summary=True)
                    st.markdown("---")
        with col2:
            st.metric("Articles", trend["count"])


# ── Sidebar ─────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("🔭 WTO AI Observatory")
    if st.button("⬇️ Fetch new articles", type="primary"):
        with st.spinner("Fetching articles from all sources…"):
            from ingestion.sources import run_all
            n = run_all()
        st.success(f"Done — {n} new articles ingested.")
        st.rerun()
    if st.button("🔄 Refresh profiler"):
        reset_profiler()
        st.success("Audience profiler reset.")
    st.divider()
    stats = get_stats()
    st.metric("Total articles indexed", stats["total"])
    st.caption("By source")
    for row in stats["by_source"][:16]:
        st.text(f"{row['source'][:26]}: {row['count']}")

DAYS_FILTER = 30
all_articles = get_articles(limit=3000)
cutoff = datetime.now(timezone.utc) - timedelta(days=DAYS_FILTER)
articles = [a for a in all_articles if (dt := parse_dt(a.get("published_at"))) and dt >= cutoff]

article_count = len(articles)

st.title("🔭 WTO AI Trends Observatory")
st.caption(
    f"Last **{DAYS_FILTER} days** · "
    f"**{article_count}** articles · "
    f"*What AI developments matter for trade, regulation, development, public-sector use, standards, IP, data governance, labour markets, and institutional risk?*"
)

tab_picks, tab_emerging, tab_wto, tab_tools, tab_sources, tab_how = st.tabs([
    "⭐ Top Picks",
    "🧬 Emerging Topics",
    "🌐 WTO Themes",
    "🛠️ AI Tools",
    "📡 Sources",
    "ℹ️ How It Works",
])

# ── TAB 1: Top Picks ─────────────────────────────────────────────────────────
with tab_picks:
    picks_col1, picks_col2, picks_col3 = st.columns([2, 3, 1])
    with picks_col1:
        aud_options = ["all"] + list(AUDIENCE_LABELS.keys())
        aud_labels = {"all": "🗂️ All Articles"} | {k: f"{AUDIENCE_ICONS[k]} {AUDIENCE_LABELS[k]}" for k in AUDIENCE_LABELS}
        aud_sel = st.radio(
            "Audience",
            aud_options,
            format_func=lambda x: aud_labels[x],
        )
    with picks_col2:
        picks_kw = st.text_input("Filter by keyword", placeholder="e.g. copyright, tariff, GPT-4", key="picks_kw")
        all_source_names = sorted({a["source"] for a in all_articles if a.get("source")})
        picks_sources = st.multiselect("Filter by source", all_source_names, placeholder="All sources", key="picks_sources", label_visibility="collapsed")
    with picks_col3:
        st.empty()

    st.caption(
        "All Articles: sorted by date. Audience views: ranked by semantic similarity · recency · engagement."
    )
    st.markdown("---")

    if aud_sel == "all":
        pool = sorted(articles, key=lambda a: a.get("published_at") or "", reverse=True)
        all_picks = [(a, {}) for a in pool]
        header_label = f"🗂️ All Articles — {len(articles)} articles"
    else:
        all_picks = get_top_picks(articles, aud_sel, all_articles=all_articles, n=len(articles))
        header_label = f"{AUDIENCE_ICONS[aud_sel]} {AUDIENCE_LABELS[aud_sel]} — {len(all_picks)} articles"

    if picks_kw.strip():
        import re as _re
        phrases = [_re.compile(r'\b' + _re.escape(p.strip().lower())) for p in picks_kw.split(",") if p.strip()]
        all_picks = [
            (art, bd) for art, bd in all_picks
            if all(p.search(f"{art.get('title','')} {art.get('summary','')}".lower()) for p in phrases)
        ]
        header_label = header_label.split(" — ")[0] + f" — {len(all_picks)} articles"

    if picks_sources:
        all_picks = [(art, bd) for art, bd in all_picks if art.get("source") in picks_sources]
        header_label = header_label.split(" — ")[0] + f" — {len(all_picks)} articles"

    st.subheader(header_label)
    if not all_picks:
        st.info("No articles match in this time window.")
    else:
        lines = []
        for i, (art, breakdown) in enumerate(all_picks, 1):
            meta = SOURCE_TYPE_META.get(art.get("source_type", ""), {})
            src_emoji = meta.get("emoji", "")
            lines.append(
                f"{i}. [{art['title']}]({art['url']})  \n"
                f"   <small>{src_emoji} {art['source']} · {fmt_date(art.get('published_at'))}</small>"
            )
        st.markdown("\n\n".join(lines), unsafe_allow_html=True)

# ── TAB 2: Emerging Topics ───────────────────────────────────────────────────
with tab_emerging:
    st.subheader("Emerging Topics")

    RECENT_DAYS = 7

    st.caption(
        f"Which AI topics are most active right now? "
        f"Shows article mentions in the last {RECENT_DAYS} days against the last {DAYS_FILTER}-day total."
    )

    with st.expander("ℹ️ How these keywords are chosen"):
        st.markdown(
            f"**{len(SIGNAL_TERMS)} curated signal terms** hand-picked to cover the WTO AI Advisory Group's mandate areas:\n\n"
            "- **AI models & capabilities (14)** — ChatGPT, GPT-4, Claude, Gemini, DeepSeek, Grok, LLaMA, generative AI, large language model, AI agent, agentic AI, multimodal, foundation model, reasoning model\n"
            "- **AI policy & governance (7)** — EU AI Act, AI regulation, AI governance, AI safety, AI liability, AI standards, algorithmic accountability\n"
            "- **Trade & WTO (10)** — export controls, chip ban, semiconductor, digital trade, trade policy, tariff, WTO, data localization, data sovereignty, tech decoupling\n"
            "- **IP & legal (4)** — AI copyright, training data, WIPO, fair use\n"
            "- **Labour & economy (5)** — automation, AI jobs, workforce, layoffs, productivity\n"
            "- **Development & access (3)** — Global South, digital divide, AI access\n"
            "- **Trade disputes & geopolitics (12)** — Trump, trade war, protectionism, digital services tax, WTO reform, dispute settlement, TRIPS, subsidy, Section 301, China tariff, sanctions, tech nationalism\n"
            "- **WTO mandate areas (14)** — e-commerce, trade facilitation, market access, carbon border, fisheries, food security, agriculture, government procurement, GATS, supply chain, Aid for Trade, MSME, CPTPP, RCEP\n\n"
            f"Cards show articles in the last {RECENT_DAYS} days vs the last {DAYS_FILTER}-day total. Sorted by most active this week."
        )

    st.markdown("---")

    velocity = compute_velocity(all_articles, recent_days=RECENT_DAYS, total_days=DAYS_FILTER)

    if not velocity:
        st.info("No articles found for tracked terms in the last 7 days.")
    else:
        st.markdown(f"#### Surging — last {RECENT_DAYS} days")
        cols = st.columns(4)
        for i, item in enumerate(velocity[:16]):
            with cols[i % 4]:
                recent_share = round((item["recent"] / item["total"]) * 100) if item["total"] else 100
                if item["recent"] == item["total"]:
                    border = "#0068c9"
                    badge = "🆕 All this week"
                elif recent_share >= 50:
                    border = "#21c354"
                    badge = f"↑ {recent_share}% this week"
                else:
                    border = "#888888"
                    badge = f"{recent_share}% this week"
                sub = f"{item['recent']} of {item['total']} articles in last {DAYS_FILTER} days"
                st.markdown(
                    f"<div style='border-left:4px solid {border};padding:10px 12px;"
                    f"border-radius:4px;background:#f8f9fa;margin-bottom:10px'>"
                    f"<div style='font-size:1em;font-weight:700;margin-bottom:3px'>{item['term']}</div>"
                    f"<div style='color:{border};font-size:0.8em;font-weight:600'>{badge}</div>"
                    f"<div style='color:#888;font-size:0.75em'>{sub}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

    # ── Keyword search ─────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("#### Search all indexed articles")
    em_kw = st.text_input(
        "Keyword search",
        placeholder="e.g. export controls, WIPO, agentic AI",
        key="em_kw",
        label_visibility="collapsed",
    )
    if em_kw.strip():
        # Split on commas; use left-boundary regex so "ai agent" doesn't match "openai agents"
        import re as _re
        phrases = [_re.compile(r'\b' + _re.escape(p.strip().lower())) for p in em_kw.split(",") if p.strip()]
        kw_hits = [
            a for a in articles
            if all(p.search(f"{a.get('title','')} {a.get('summary','')}".lower()) for p in phrases)
        ]
        kw_hits.sort(key=lambda a: a.get("published_at") or "", reverse=True)
        st.caption(f"{len(kw_hits)} articles matching **{em_kw.strip()}** — sorted by date, newest first")
        if kw_hits:
            lines = []
            for i, art in enumerate(kw_hits[:50], 1):
                meta = SOURCE_TYPE_META.get(art.get("source_type", ""), {})
                lines.append(
                    f"{i}. [{art['title']}]({art['url']})  \n"
                    f"   <small>{meta.get('emoji','')} {art['source']} · {fmt_date(art.get('published_at'))}</small>"
                )
            st.markdown("\n\n".join(lines), unsafe_allow_html=True)
        else:
            st.info("No articles found. Try a broader term.")


# ── TAB 3: WTO Themes ────────────────────────────────────────────────────────
with tab_wto:
    st.subheader("WTO Theme Overview")
    st.caption(
        f"12 WTO functional areas · {article_count} articles · last {DAYS_FILTER} days · sorted by article volume"
    )
    wto_trends = detect_news_trends(articles)
    if not wto_trends:
        st.info("Not enough articles to detect trends. Try fetching more data.")
    else:
        max_c = wto_trends[0]["count"]
        for t in wto_trends:
            bar = "█" * int(t["count"] / max_c * 20) + "░" * (20 - int(t["count"] / max_c * 20))
            with st.expander(f"**{t['name']}** — {t['count']} articles  `{bar}`"):
                for art in t["articles"]:
                    render_card(art, inline_summary=True)
                    st.markdown("---")

# ── TAB 4: AI Tools ──────────────────────────────────────────────────────────
with tab_tools:
    st.subheader("AI Tools for WTO Staff")
    st.caption(
        "Reference guide to AI tools by use case, with benchmark criteria. "
        "Scores change frequently — see the leaderboard links for current rankings."
    )

    BENCHMARK_GLOSSARY = {
        "Arena ELO": ("Chatbot Arena ELO", "Human preference in blind head-to-head votes. Two models answer the same question anonymously and users pick the better response. ELO goes up when you win, down when you lose — same system as chess rankings. Higher = humans prefer this model in real use."),
        "MMLU": ("MMLU — Massive Multitask Language Understanding", "A written exam across 57 subjects: law, medicine, history, economics, mathematics, ethics, and more. Score = % of questions answered correctly. 87% means 87 out of 100 right across all subjects."),
        "GPQA Diamond": ("GPQA Diamond — Graduate-Level Google-Proof Q&A", "Questions written by PhD experts in biology, chemistry, and physics, designed so Googling won't help — you have to reason through them. Human domain experts score ~65% on their own subject. 76% = outperforms most human experts."),
        "HumanEval": ("HumanEval pass@1", "A set of Python coding problems. The model gets one attempt to write a function that passes all unit tests. Score = % of problems solved correctly on the first try."),
        "SWE-bench": ("SWE-bench Verified", "Real GitHub issues from open-source projects. The model must write a patch that fixes the bug and passes the full test suite. Much harder than HumanEval — tests end-to-end software engineering ability."),
        "DS-1000": ("DS-1000", "1,000 data science coding problems across pandas, numpy, scikit-learn, matplotlib, and others. Score = % solved correctly. Closer to what analysts actually do than generic coding tests."),
        "LegalBench": ("LegalBench", "162 legal reasoning tasks covering contract analysis, statutory interpretation, issue spotting, and more. Score = average % correct across tasks. Scores vary widely by legal domain."),
        "COMET": ("COMET score", "A learned metric trained on human translation quality judgements — more reliable than older BLEU scores. Scale roughly 0–100; scores above 84 are considered high quality for most language pairs."),
    }

    TOOL_CATEGORIES = [
        {
            "emoji": "💬",
            "category": "General chatbot",
            "tools": ["ChatGPT (OpenAI)", "Claude (Anthropic)", "Gemini (Google)", "Copilot (Microsoft)"],
            "use": "Drafting, summarising, Q&A, reasoning",
            "criteria": ["Output quality & coherence", "Source citation", "Data privacy / zero-retention option", "Multilingual ability"],
            "scores": {
                "as_of": "June 2025 · Chatbot Arena ELO + MMLU + GPQA Diamond",
                "headers": ["Model", "Arena ELO", "MMLU", "GPQA Diamond"],
                "rows": [
                    ["Claude Opus 4", "~1,420", "89.4%", "76.4%"],
                    ["GPT-4o (May 2024)", "~1,390", "87.2%", "53.6%"],
                    ["Gemini 2.5 Pro", "~1,380", "89.5%", "84.0%"],
                    ["Copilot (GPT-4o)", "~1,350", "~87%", "—"],
                ],
            },
            "benchmarks": [
                ("Chatbot Arena (live ELO)", "https://lmarena.ai"),
                ("Artificial Analysis intelligence index", "https://artificialanalysis.ai"),
            ],
            "wto_note": "Claude and Gemini offer API-level zero-retention; check data-processing terms before pasting sensitive content.",
        },
        {
            "emoji": "💻",
            "category": "Coding assistant",
            "tools": ["GitHub Copilot", "Cursor", "Amazon CodeWhisperer", "Codeium"],
            "use": "Code generation, debugging, refactoring",
            "criteria": ["Code correctness", "IDE integration", "Security scanning", "Language coverage"],
            "scores": {
                "as_of": "June 2025 · HumanEval pass@1 (underlying model scores)",
                "headers": ["Underlying model", "HumanEval pass@1", "SWE-bench Verified"],
                "rows": [
                    ["Claude 3.5 Sonnet (Cursor)", "92.0%", "49.0%"],
                    ["GPT-4o (GitHub Copilot)", "90.2%", "38.8%"],
                    ["Gemini 1.5 Pro", "84.1%", "—"],
                    ["CodeWhisperer (varies)", "~70–80%", "—"],
                ],
            },
            "benchmarks": [
                ("EvalPlus leaderboard", "https://evalplus.github.io/leaderboard.html"),
                ("SWE-bench", "https://www.swebench.com"),
            ],
            "wto_note": "GitHub Copilot Business offers an IP indemnity clause — relevant for official outputs.",
        },
        {
            "emoji": "🔍",
            "category": "Research assistant",
            "tools": ["Perplexity AI", "Elicit", "Consensus", "Semantic Scholar"],
            "use": "Literature search, news monitoring, evidence synthesis",
            "criteria": ["Source quality & recency", "Citation reliability", "Hallucination rate", "Domain coverage"],
            "scores": {
                "as_of": "2024 · FRAMES factual retrieval benchmark (citation accuracy)",
                "headers": ["Tool", "Citation accuracy", "Hallucination rate", "Notes"],
                "rows": [
                    ["Perplexity Pro", "~80%", "Low–medium", "Web + academic sources"],
                    ["Elicit", "~90%", "Low", "Academic papers only"],
                    ["Consensus", "~85%", "Low", "Peer-reviewed only"],
                    ["ChatGPT (no search)", "~40–60%", "High", "No real citations"],
                ],
            },
            "benchmarks": [
                ("FRAMES benchmark", "https://arxiv.org/abs/2409.12941"),
            ],
            "wto_note": "Elicit and Consensus are built on peer-reviewed literature — more reliable than general chatbots for policy evidence.",
        },
        {
            "emoji": "📊",
            "category": "Data analysis assistant",
            "tools": ["ChatGPT Advanced Data Analysis", "Excel Copilot", "Power BI Copilot", "Julius AI"],
            "use": "Data cleaning, chart generation, statistical analysis",
            "criteria": ["Reproducibility", "File format handling", "Explainability of steps", "Error recovery"],
            "scores": {
                "as_of": "2024 · DS-1000 code correctness benchmark",
                "headers": ["Model", "DS-1000 score", "Notes"],
                "rows": [
                    ["GPT-4o (ChatGPT ADA)", "~63%", "Best general option"],
                    ["Claude 3.5 Sonnet", "~61%", "Strong explainability"],
                    ["Excel Copilot", "N/A", "No public benchmark; formula-focused"],
                    ["Julius AI", "N/A", "Tailored for data; no public score"],
                ],
            },
            "benchmarks": [
                ("DS-1000 benchmark", "https://ds1000-code-gen.github.io"),
            ],
            "wto_note": "ChatGPT Advanced Data Analysis runs code in a sandbox — verify outputs before use in official documents.",
        },
        {
            "emoji": "⚖️",
            "category": "Legal & policy assistant",
            "tools": ["Harvey AI", "Lexis+ AI", "Westlaw AI", "NotebookLM (Google)"],
            "use": "Legal drafting, policy research, document review",
            "criteria": ["Jurisdiction coverage", "Source traceability", "Hallucination rate on legal facts", "Confidentiality"],
            "scores": {
                "as_of": "2024 · LegalBench (general models; Harvey/Lexis+ AI not publicly benchmarked)",
                "headers": ["Model", "LegalBench avg.", "Notes"],
                "rows": [
                    ["GPT-4 (Westlaw/Harvey base)", "~65–70%", "Strong across tasks"],
                    ["Claude 3 Opus", "~62%", "Good on long documents"],
                    ["Harvey AI", "Not published", "Enterprise; built on GPT-4"],
                    ["Lexis+ AI", "Not published", "Grounded in Lexis database"],
                ],
            },
            "benchmarks": [
                ("LegalBench", "https://hazyresearch.stanford.edu/legalbench/"),
            ],
            "wto_note": "Harvey and Lexis+ AI are purpose-built for legal use with audit trails — preferable to general chatbots for legal drafting.",
        },
        {
            "emoji": "🌐",
            "category": "Translation & writing",
            "tools": ["DeepL", "Microsoft Translator", "Google Translate", "Grammarly"],
            "use": "Translation, editing, tone adjustment",
            "criteria": ["Translation quality (COMET score)", "Institutional tone preservation", "Language pair coverage", "Glossary/term control"],
            "scores": {
                "as_of": "WMT23 · COMET-22 score (EN→FR, higher = better, max ~100)",
                "headers": ["Tool", "COMET score (EN→FR)", "Language pairs", "Glossary support"],
                "rows": [
                    ["DeepL Pro", "~86.5", "31 languages", "Yes"],
                    ["Google Translate", "~85.2", "243 languages", "No"],
                    ["Microsoft Translator", "~84.8", "135 languages", "Limited"],
                    ["Grammarly", "N/A", "English only", "No"],
                ],
            },
            "benchmarks": [
                ("WMT23 results", "https://machinetranslate.org/wmt"),
                ("Flores-200 multilingual", "https://github.com/facebookresearch/flores"),
            ],
            "wto_note": "DeepL's glossary feature is useful for consistent WTO terminology. Google Translate leads on language coverage (UN languages all supported).",
        },
        {
            "emoji": "🎨",
            "category": "Creative & presentation tools",
            "tools": ["Canva AI", "Adobe Firefly", "Gamma", "Runway", "Sora (OpenAI)", "ElevenLabs"],
            "use": "Presentations, posters, reports, video, voiceover, scripts",
            "criteria": ["Output quality & brand control", "Template library", "Video/image generation quality", "Export formats & accessibility"],
            "scores": {
                "as_of": "2025 · No universal benchmark — indicative quality ratings from user studies",
                "headers": ["Tool", "Best for", "AI features", "Free tier?"],
                "rows": [
                    ["Canva AI", "Presentations, posters", "Text-to-image, Magic Write, resize", "Yes"],
                    ["Gamma", "Slide decks from prompts", "Full deck from text prompt", "Yes"],
                    ["Adobe Firefly", "Images, graphics, video", "Text-to-image, generative fill", "Limited"],
                    ["Runway Gen-3", "Video generation/editing", "Text-to-video, image-to-video", "Limited"],
                    ["Sora (OpenAI)", "High-quality video", "Text-to-video up to 1 min", "ChatGPT Plus"],
                    ["ElevenLabs", "Voiceover, audio scripts", "Voice cloning, multilingual TTS", "Yes"],
                ],
            },
            "benchmarks": [],
            "wto_note": "Gamma is the fastest way to turn a briefing note into a slide deck. Canva AI is best for posters and social assets with WTO branding. Check IP terms before using AI-generated images in official publications.",
        },
        {
            "emoji": "🧪",
            "category": "Open-source LLM stack",
            "tools": ["Ollama", "Hugging Face", "LangChain", "LlamaIndex"],
            "use": "Internal prototypes, offline/air-gapped use, custom pipelines",
            "criteria": ["Data control & sovereignty", "Deployment cost", "Model quality vs. API alternatives", "Maintenance burden"],
            "scores": {
                "as_of": "June 2025 · Open LLM Leaderboard — top deployable models via Ollama/HuggingFace",
                "headers": ["Model", "MMLU", "Size", "Runs locally?"],
                "rows": [
                    ["Llama 3.3 70B", "86.0%", "70B params", "Yes (GPU needed)"],
                    ["Mistral Large 2", "84.0%", "123B params", "Yes (high-end GPU)"],
                    ["Qwen2.5 72B", "86.1%", "72B params", "Yes (GPU needed)"],
                    ["Phi-3 Mini 3.8B", "68.8%", "3.8B params", "Yes (CPU feasible)"],
                ],
            },
            "benchmarks": [
                ("Open LLM Leaderboard", "https://huggingface.co/spaces/open-llm-leaderboard/open_llm_leaderboard"),
                ("HELM (Stanford)", "https://crfm.stanford.edu/helm/"),
            ],
            "wto_note": "Best for use cases where data cannot leave WTO infrastructure. Llama 3.3 70B is the best quality/cost trade-off if a GPU server is available.",
        },
    ]

    for cat in TOOL_CATEGORIES:
        with st.expander(f"{cat['emoji']} **{cat['category']}** — {', '.join(cat['tools'][:2])} …"):
            col_left, col_right = st.columns([1, 1])

            with col_left:
                st.markdown("**Tools**")
                for t in cat["tools"]:
                    st.markdown(f"- {t}")
                st.markdown(f"**Main use**  \n{cat['use']}")
                st.markdown("**What to evaluate**")
                for c in cat["criteria"]:
                    st.markdown(f"- {c}")

            with col_right:
                sc = cat["scores"]
                st.markdown(f"**Benchmark scores** · *{sc['as_of']}*")
                header_row = "| " + " | ".join(sc["headers"]) + " |"
                divider_row = "|" + "|".join(["---"] * len(sc["headers"])) + "|"
                data_rows = ["| " + " | ".join(r) + " |" for r in sc["rows"]]
                st.markdown("\n".join([header_row, divider_row] + data_rows))

                # Show explanations for benchmarks used in this category
                relevant = [
                    (title, desc)
                    for key, (title, desc) in BENCHMARK_GLOSSARY.items()
                    if any(key in h for h in sc["headers"])
                ]
                if relevant:
                    with st.popover("📖 What do these benchmarks measure?"):
                        for title, desc in relevant:
                            st.markdown(f"**{title}**")
                            st.caption(desc)

                if cat["benchmarks"]:
                    st.markdown("**Live leaderboards**")
                    for label, url in cat["benchmarks"]:
                        st.markdown(f"- [{label}]({url})")

            st.info(f"🏛️ **WTO note:** {cat['wto_note']}")

    st.markdown("---")
    st.caption(
        "Benchmark scores shift with every model release. "
        "This guide covers criteria and sources — check the linked leaderboards for current numbers. "
        "For procurement or data-privacy questions, contact IT."
    )

# ── TAB 5: Sources ───────────────────────────────────────────────────────────
with tab_sources:
    st.subheader("Monitored sources")
    st.caption("Each ✓ shows which audience Top Picks this source feeds into.")

    config = load_config()
    rss_sources = config.get("sources", {}).get("rss", [])
    aud_cfg = config.get("audiences", {})

    # Build lookup: source name → set of audiences it feeds
    aud_labels_full = {
        "economists": "📊 Economists",
        "data": "📈 Data Professionals",
        "international": "🌐 International",
        "lawyers": "⚖️ Lawyers",
    }
    aud_order = ["economists", "data", "international", "lawyers"]
    allowed_map = {
        aud: set(data.get("allowed_sources", []))
        for aud, data in aud_cfg.items()
    }

    # Header
    header = "| Source | " + " | ".join(aud_labels_full[a] for a in aud_order) + " |"
    divider = "|---|" + "|".join([":-:"] * len(aud_order)) + "|"
    rows = [header, divider]

    for src in rss_sources:
        name = src["name"]
        url = src["url"]
        checks = " | ".join(
            "✓" if name in allowed_map.get(a, set()) else ""
            for a in aud_order
        )
        rows.append(f"| [{name}]({url}) | {checks} |")

    # Add HN and Substack rows (hardcoded — not in rss config)
    hn_checks = " | ".join("✓" for _ in aud_order)
    rows.append(f"| Hacker News (Best stories) | {hn_checks} |")
    sub_checks = " | ".join(
        "✓" if "Import AI" in allowed_map.get(a, set()) else ""
        for a in aud_order
    )
    rows.append(f"| Substack (Import AI, AI Snake Oil, The Gradient) | {sub_checks} |")

    st.markdown("\n".join(rows))

# ── TAB 6: How It Works ──────────────────────────────────────────────────────
with tab_how:
    st.subheader("How the observatory works")
    st.caption("A plain-language explanation of every data, scoring, and classification decision.")

    st.markdown("---")
    st.markdown("### 1. Purpose")
    st.markdown("""
This observatory answers a single question for the **WTO AI Advisory Group**:

> *What AI developments matter for trade, regulation, development, public-sector use, standards, IP, data governance, labour markets, and institutional risk?*

It monitors AI news automatically — **no LLM, no AI generation**. Classification uses keyword matching; ranking uses sentence-transformer embeddings.
    """)

    st.markdown("---")
    st.markdown("### 2. Sources & ingestion")
    st.markdown(f"""
The observatory ingests from **26 RSS feeds** plus Hacker News best stories, refreshed every 3 hours. Articles older than **30 days** are excluded from ingestion.

**Source routing** — each audience only draws from a curated allowlist of sources relevant to their profile. If an article has no keyword match for any audience but its source is on an allowlist, it is tagged for all matching audiences as a fallback (ensuring no article goes untagged).

**AI filter** — sources marked `ai_filter: true` only ingest articles containing at least one AI-related keyword in the title or summary (prevents off-topic content from general news feeds).

See the **Sources tab** for the full source list and audience routing table.
    """)

    st.markdown("---")
    st.markdown("### 3. Audience tagging")
    st.markdown("""
Every article is scored against four audience profiles using **word-boundary keyword matching** (`\\b` regex — "trade" does not match "traded"). Each audience has a curated keyword list:

| Audience | Keyword focus |
|---|---|
| 📊 Economists | GDP, labour markets, tariffs, trade policy, automation, wages, digital economy, AI model names … |
| 📈 Data Professionals | Data engineering, MLOps, model deployment, LLMs, embeddings, RAG, AI model names … |
| 🌐 International Affairs | Geopolitics, WTO, export controls, AI governance, digital trade, AI model names … |
| ⚖️ Lawyers & Policy | Regulation, EU AI Act, GDPR, copyright, liability, legal frameworks … |

An article is tagged for an audience if its keyword score exceeds 1% of that audience's keyword list. HTML entities (e.g. `&trade;`) are unescaped before matching to prevent false positives.
    """)

    st.markdown("---")
    st.markdown("### 4. Top Picks scoring")
    st.markdown("""
Articles are ranked per audience using a **composite score**:

| Signal | Weight | Method |
|---|---|---|
| **Semantic similarity** | 60% | Sentence-transformer embeddings (`all-MiniLM-L6-v2`, CPU mode) compute cosine similarity between the article and five seed descriptions of what each audience cares about. Understands meaning — "Ford laid off workers due to automation" scores high for economists without needing "unemployment" as a keyword. |
| **Recency** | 30% | Exponential decay with **7-day half-life** — an article 7 days old scores 50%, 14 days old scores 25%. |
| **Engagement** | 10% | Hacker News only: `log(1 + score) + 0.5 × log(1 + comments)`, normalised. All other sources: neutral 0.5. |

Final score multiplied by **source authority**:

| Source type | Multiplier |
|---|---|
| AI Newsletters | × 1.4 |
| Policy & Analysis | × 1.3 |
| International News | × 1.2 |
| Hacker News | × 1.0 |

The **All Articles** view bypasses audience filtering and ranks by date only.
    """)

    st.markdown("---")
    st.markdown("### 5. Emerging Topics — keyword velocity")
    st.markdown(f"""
The Emerging Topics tab tracks **{len(SIGNAL_TERMS)} curated signal terms** across all indexed articles, comparing mentions in the selected window (7 or 30 days) against the prior window of equal length. Terms cover AI models, policy & governance, trade & WTO, IP, labour, and development. A term is shown as **🆕 New** if it had zero mentions in the prior window.

The tab also includes a **full-corpus keyword search** — searches all indexed articles by title and summary.
    """)

    st.markdown("---")
    st.markdown("### 6. WTO Themes classification (12 areas)")
    st.markdown("""
Articles are matched to WTO functional areas using **word-boundary keyword scoring**. Any keyword hit surfaces the article under that area; articles are sorted by hit count + recency boost.

| Functional Area | Focus |
|---|---|
| Trade Policy | WTO frameworks, trade agreements, tariffs, negotiations |
| Market Access | Digital goods, non-tariff barriers, export controls, chip restrictions |
| Intellectual Property | Copyright, patents, training data rights, WIPO |
| Digital Trade | Cross-border data, e-commerce, data localisation, digital services |
| Customs & Trade Facilitation | AI in customs, supply chain, trade compliance |
| Trade Statistics | Economic data, forecasting, trade measurement, analytics |
| Technical Assistance | Technology transfer, WTO programs, expert advice |
| Capacity Building | Skills, reskilling, digital literacy, workforce development |
| Dispute Settlement | WTO panels, arbitration, trade remedies, rulings |
| Development | Global South, digital divide, LDCs, inequality |
| Legal Affairs | Regulation, compliance, EU AI Act, liability, governance |
| AI Adoption Stories | Real-world AI deployment, case studies, productivity gains, digital transformation |
    """)

    st.markdown("---")
    st.markdown("### 7. Known limitations")
    st.markdown("""
- **Audience tagging pool is keyword-gated** — semantic ranking is only applied to articles that pass the initial keyword filter. Relevant articles using unusual vocabulary may not reach the ranking stage.
- **Many international org feeds are inaccessible** — WTO, OECD, IMF, World Bank, ILO RSS feeds are blocked or empty. The observatory relies on secondary coverage (Politico, VoxEU, MIT TR, Project Syndicate) for content about these institutions.
- **Engagement signal is thin** — only Hacker News provides engagement data. Citation counts or social shares would improve ranking quality.
- **Sentence transformer runs on CPU** — embedding generation is slower than GPU; profiler is cached in memory and reset via the sidebar button.
- **English only** — no cross-language monitoring.
- **Google Trends removed** — previously used pytrends but removed due to rate limiting instability. Keyword velocity from the article corpus is now the primary trend signal.
    """)
