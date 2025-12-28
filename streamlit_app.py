"""
Streamlit App for LLM Agent
Connects to FastAPI backend (local or GCP Cloud Run)
"""

import os
import json
from datetime import datetime

import requests
import streamlit as st

# Configuration - Set your API base URL (no trailing slash)
DEFAULT_API_URL = "https://llm-agent-api-793786022526.asia-southeast2.run.app"
API_URL = os.getenv("API_URL", DEFAULT_API_URL).rstrip("/")

# Page config
st.set_page_config(
    page_title="Olist LLM Agent Chat",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "session_id" not in st.session_state:
    st.session_state.session_id = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
if "agent_mode" not in st.session_state:
    st.session_state.agent_mode = "auto"  # Default to auto mode
if "pending_message" not in st.session_state:             # <--- TAMBAHKAN INI
    st.session_state.pending_message = None   
    
# Sidebar

st.sidebar.image("sidebar_banner.png", use_container_width=True)

with st.sidebar:
    st.title("⚙️ Settings")

    api_url_input = st.text_input(
        "API URL",
        value=API_URL,
        help="Your FastAPI backend URL (e.g., http://localhost:8080 or Cloud Run URL)",
    )
    if api_url_input:
        API_URL = api_url_input.rstrip("/")

    # Agent mode selector
    st.session_state.agent_mode = st.selectbox(
        "Agent Mode",
        options=["auto", "sql", "qdrant"],
        index=0,
        help="Auto: Let AI choose | SQL: Structured data | Qdrant: Product reviews"
    )

    st.divider()

    if st.button("🔌 Test Connection", use_container_width=True):
        try:
            response = requests.get(f"{API_URL}/health", timeout=5)
            if response.status_code == 200:
                st.success("✅ Connected to API!")
                data = response.json()
                st.json(data)
            else:
                st.error(f"❌ API returned status {response.status_code}")
        except requests.exceptions.RequestException as e:
            st.error(f"❌ Connection failed: {str(e)}")

    st.divider()

    st.subheader("📊 Session Info")
    st.text(f"Session ID: {st.session_state.session_id}")
    st.text(f"Messages: {len(st.session_state.messages)}")
    st.text(f"Current Mode: {st.session_state.agent_mode.upper()}")

    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
    
    st.divider()
    st.sidebar.markdown("### About Us")

    if st.sidebar.button("Product", use_container_width=True):
        st.session_state.page = "Product"

    if st.sidebar.button("Profile", use_container_width=True):
        st.session_state.page = "Profile"

    if st.sidebar.button("Career", use_container_width=True):
        st.session_state.page = "Career"
    
    
# ======================
# MAIN PAGE (HANYA TAMPIL JIKA page == None)
# ======================
if st.session_state.get("page") is None:

    st.image("main_banner.png", use_container_width=True)

    st.markdown("""
    ### 💬 Chat with your data using AI
    Ask questions about products, orders, reviews, and get intelligent insights powered by dual agents.
    """)

    # Display chat history
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant" and "metadata" in message and message["metadata"]:
                metadata = message["metadata"]
                if "agents" in metadata and metadata["agents"]:
                    st.caption(f"🤖 {', '.join(metadata['agents'])}")
                if "agent_choice" in metadata:
                    st.caption(f"🎯 Routed to: {metadata['agent_choice']}")

    # Process pending message (from Quick Start)
    if st.session_state.pending_message:
        prompt = st.session_state.pending_message
        st.session_state.pending_message = None
    else:
        prompt = None

    # Chat input
    if not prompt:
        prompt = st.chat_input("💭 Ask me anything about products, orders, or reviews...")

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        try:
            payload = {
                "message": prompt,
                "agent": st.session_state.agent_mode,
                "session_id": st.session_state.session_id,
            }

            with st.chat_message("assistant"):
                with st.spinner("🤔 Analyzing your question..."):
                    resp = requests.post(
                        f"{API_URL}/chat",
                        json=payload,
                        timeout=60,
                        headers={"Content-Type": "application/json"},
                    )

                    if resp.status_code == 200:
                        data = resp.json()
                        answer = data.get("agent_response", "No response received")
                        agents_used = data.get("agents_used", [])
                        agent_choice = data.get("agent_choice", "unknown")

                        st.markdown(answer)

                        if agents_used:
                            st.caption(f"🤖 Agents: {', '.join(agents_used)}")
                        if agent_choice and st.session_state.agent_mode == "auto":
                            st.caption(f"🎯 Auto-routed to: **{agent_choice.upper()}**")

                        st.session_state.messages.append({
                            "role": "assistant",
                            "content": answer,
                            "metadata": {
                                "agents": agents_used,
                                "agent_choice": agent_choice,
                                "mode": st.session_state.agent_mode,
                            },
                        })
                    else:
                        try:
                            error_detail = resp.json()
                            error_body = json.dumps(error_detail, indent=2)
                            error_text = f"❌ API Error {resp.status_code}\n\n```json\n{error_body}\n```"
                        except Exception:
                            error_text = f"❌ API Error {resp.status_code}\n\n{resp.text}"
                        st.error(error_text)
                        st.session_state.messages.append({
                            "role": "assistant",
                            "content": error_text,
                            "metadata": None,
                        })

        except requests.exceptions.Timeout:
            st.error("⏱️ Request Timeout")
        except requests.exceptions.ConnectionError:
            st.error(f"🔌 Cannot reach API `{API_URL}`")
        except Exception as e:
            st.error(f"⚠️ {e}")

    # Quick action buttons (only show if no active chat)
    if len(st.session_state.messages) == 0:
        st.subheader("🚀 Quick Start")
        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("📊 Product Statistics", use_container_width=True):
                st.session_state.pending_message = "Berapa total produk yang dijual?"
                st.rerun()

        with col2:
            if st.button("⭐ Review Analysis", use_container_width=True):
                st.session_state.pending_message = "Show me customer review summary for perfume products"
                st.rerun()

        with col3:
            if st.button("💰 Price Analysis", use_container_width=True):
                st.session_state.pending_message = "What is the average price of products by category?"
                st.rerun()


if "page" not in st.session_state:
    st.session_state.page = None

page = st.session_state.page
# ======================
# 4. PRODUCT
# ======================
if page == "Product":
    st.title("What is SmartStack?")

    st.markdown("""
SmartStack Commerce Intelligence AI is an LLM-powered analytics assistant developed in partnership between **Cahyo Intelligence x Olist**. Designed to interact through natural language, it enables users to analyze e-commerce data without dashboards or SQL queries.

Rather than functioning as a consumer-facing shopping bot, SmartStack operates as a **decision intelligence layer** — helping teams interrogate data, surface trends, and validate hypotheses in real time.

SmartStack combines:
- **RAG (Retrieval-Augmented Generation)** for understanding and summarizing customer review data  
- **SQL Agent** for querying structured data (pricing, logistics, payments, seller performance)  
- **Orchestrator Agent** to detect intent and route each request to the correct analytical workflow  

Our mission is to remove technical complexity and allow both technical and non-technical users to extract value from Olist’s dataset through simple, conversational inputs.
    """)

    st.title("What problem does SmartStack solve?")

    st.markdown("""
Today’s e-commerce data environments produce large volumes of fragmented information across multiple systems. While rich in potential value, data is often underutilized due to:

- Siloed tables and inconsistent data accessibility  
- High volumes of unstructured review text  
- The need for specialized technical skills (SQL, BI tools)

**SmartStack addresses a core question:**

> How can e-commerce transaction and review data be transformed into business intelligence, accessible through natural language?

By enabling rapid exploration and insight-generation, SmartStack reduces dependency on analysts for basic queries and shortens the path between question → answer → action.
    """)

    st.title("Who is SmartStack for?")

    st.markdown("""
SmartStack is designed for teams who need actionable intelligence without technical overhead. Key users include:

**Primary users**
- E-commerce and business analysts looking for rapid category, seller, pricing, and review insights  
- Product and operations managers diagnosing performance bottlenecks (e.g., slow delivery regions, problematic sellers)  
- Merchants seeking category benchmarking or internal performance simulations  

**Secondary users**
- Data science and AI learners using the platform for experimentation or education  
- Internal stakeholders conducting AI-driven analytics demonstrations  

SmartStack is **not** intended for end consumers seeking product recommendations, nor for brand-level or SKU-level comparison as a replacement for commercial intelligence suites.
    """)

    if st.button("← Back to Home", key="back_home", help="Back to Home"):
        st.session_state.page = None
        st.rerun()

    st.stop()
# ======================
# 5. Profile
# ======================
elif page == "Profile":
    st.title("Who Are We?")

    st.markdown("""
**Cahyo Intelligence** takes its name from the Indonesian word *cahya*, meaning *light* — a reflection of our philosophy: bringing clarity to the complexity of data and artificial intelligence.

We are a team focused on building applied AI and data solutions, with expertise spanning data analytics, product management, artificial intelligence, and engineering. Our work centers on turning real-world business problems into practical, scalable systems.

Guided by principles of precision, transparency, and measurable impact, our mission is to transform complex datasets into insights that are accessible, relevant, and actionable for better decision-making.
    """)

    st.image(
        "team.png",
        use_container_width=True
    )

    if st.button("← Back to Home", key="back_home", help="Back to Home"):
        st.session_state.page = None
        st.rerun()

    st.stop()

# ======================
# 6. KARIR
# ======================

elif page == "Career":
    st.title("Join Our Team")

    st.markdown("""
We are always open to meeting talented individuals passionate about shaping the future of AI and data.

We welcome interest from professionals with experience in:
- Data Analytics  
- AI / Machine Learning Engineering  
- Product Management  
- Software Engineering  

If you’d like to explore opportunities with us, please reach out to our internal team or share your details for future openings.
    """)

    if st.button("← Back to Home", key="back_home", help="Back to Home"):
        st.session_state.page = None
        st.rerun()

    st.stop()


# Footer
st.divider()
st.markdown(
    """
<div style='text-align: center; color: gray;'>
    <small>Powered by FastAPI + SQLite + Qdrant + OpenAI | Deployed on GCP Cloud Run</small>
</div>
""",
    unsafe_allow_html=True,
)
