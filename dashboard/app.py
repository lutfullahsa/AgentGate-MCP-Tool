import os
import requests
import pandas as pd
import plotly.express as px
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
DEFAULT_ADMIN_KEY = os.getenv("MASTER_ADMIN_KEY", "ag_admin_secret_key_change_me")

st.set_page_config(
    page_title="AgentGate — MCP Security & FinOps Gateway",
    page_icon="🛡️",
    layout="wide",
)

TEXTS = {
    "en": {
        "title": "🛡️ AgentGate — Multi-Tenant MCP Security & FinOps Gateway",
        "subtitle": "Real-time SQL AST Firewall, Token Cost Governance, and Infinite Loop Circuit Breaker for AI Agents",
        "lang_label": "Language",
        "switch_to_tr": "Türkçe (TR)",
        "stay_en": "English (EN)",
        "sidebar_setup": "⚙️ Gateway Connection & Demo Setup",
        "api_url": "FastAPI Gateway URL",
        "admin_key": "Master Admin Key",
        "tenant_filter": "Tenant Scope Filter",
        "all_tenants": "All Tenants (Global View)",
        "bootstrap_btn": "🚀 Initialize Demo Tenant & Agent",
        "bootstrap_ok": "Demo environment created and loaded into active session.",
        "active_creds": "Active Session Credentials",
        "kpi_calls": "Total MCP Calls",
        "kpi_blocked": "Blocked Threats / Loops",
        "kpi_spend": "Total Spend (USD)",
        "kpi_savings": "Est. Savings (USD)",
        "tab_sim": "⚡ Live Attack & Loop Simulator",
        "tab_agents": "🤖 Agents & Budget Governance",
        "tab_logs": "📜 Immutable Audit Logs",
        "sim_header": "Test AI Agent Requests Against Live Security & FinOps Policies",
        "sim_desc": "Execute real-time scenarios to observe SQL AST inspection, budget caps, and loop circuit breaking.",
        "btn_safe": "✅ Run Safe SQL Query (sales_orders)",
        "btn_table": "🚫 Attack Restricted Table (payroll)",
        "btn_scan": "⚠️ Full Table Scan (No WHERE)",
        "btn_loop": "🔁 Trigger Infinite Loop (6x Calls)",
        "custom_sql": "Or Test Custom SQL Query:",
        "btn_custom": "Send Custom Query to Gate",
        "sim_allowed": "ALLOWED | Cost: ${cost} | Rewritten SQL: `{sql}`",
        "sim_blocked": "{decision} | Reason: {reason}",
        "agents_header": "Registered AI Agents & Circuit Breaker Status",
        "status_active": "🟢 ACTIVE",
        "status_suspended": "🔴 SUSPENDED",
        "daily_spend": "Daily Spend",
        "unsuspend_btn": "🔓 Unsuspend Agent",
        "unsuspend_ok": "Agent reactivated successfully.",
        "logs_header": "Real-Time FinOps & Security Audit Trail",
        "filter_decision": "Filter by Decision",
        "all_decisions": "ALL",
        "download_csv": "⬇️ Export FinOps Audit CSV",
        "chart_title": "Gateway Decisions Breakdown",
        "no_creds": "Click 'Initialize Demo Tenant & Agent' in the sidebar first to generate test credentials.",
        "conn_err": "Cannot reach FastAPI backend. Ensure uvicorn or docker-compose is running.",
    },
    "tr": {
        "title": "🛡️ AgentGate — Çok Kiracılı MCP Güvenlik & FinOps Geçidi",
        "subtitle": "Yapay Zeka Ajanları İçin Gerçek Zamanlı SQL AST Güvenlik Duvarı, Token Maliyet Yönetişimi ve Sonsuz Döngü Kesici",
        "lang_label": "Dil Seçimi",
        "switch_to_tr": "Türkçe (TR)",
        "stay_en": "English (EN)",
        "sidebar_setup": "⚙️ Geçit Bağlantısı & Demo Kurulumu",
        "api_url": "FastAPI Geçit Adresi",
        "admin_key": "Yönetici Anahtarı (Admin Key)",
        "tenant_filter": "Kiracı (Müşteri) Filtresi",
        "all_tenants": "Tüm Kiracılar (Genel Görünüm)",
        "bootstrap_btn": "🚀 Demo Şirket & Ajan Oluştur",
        "bootstrap_ok": "Demo ortamı oluşturuldu ve aktif oturuma yüklendi.",
        "active_creds": "Aktif Oturum Kimlik Bilgileri",
        "kpi_calls": "Toplam MCP Çağrısı",
        "kpi_blocked": "Engellenen Tehdit / Döngü",
        "kpi_spend": "Toplam Harcama (USD)",
        "kpi_savings": "Tahmini Tasarruf (USD)",
        "tab_sim": "⚡ Canlı Saldırı & Döngü Simülatörü",
        "tab_agents": "🤖 Ajanlar & Bütçe Yönetişimi",
        "tab_logs": "📜 Değişmez Denetim Günlüğü",
        "sim_header": "Yapay Zeka Ajan İsteklerini Canlı Güvenlik ve FinOps Kurallarıyla Test Edin",
        "sim_desc": "SQL AST analizini, bütçe sınırlarını ve sonsuz döngü kesicisini gerçek zamanlı senaryolarla test edin.",
        "btn_safe": "✅ Güvenli SQL Sorgusu Çalıştır (sales_orders)",
        "btn_table": "🚫 Yasaklı Tablo Saldırısı (payroll)",
        "btn_scan": "⚠️ Koşulsuz Tam Tablo Taraması (WHERE Yok)",
        "btn_loop": "🔁 Sonsuz Döngü Tetikle (6x Ardışık Çağrı)",
        "custom_sql": "Veya Özel SQL Sorgusu Test Edin:",
        "btn_custom": "Özel Sorguyu Geçide Gönder",
        "sim_allowed": "İZİN VERİLDİ | Maliyet: ${cost} | Güvenli SQL: `{sql}`",
        "sim_blocked": "{decision} | Neden: {reason}",
        "agents_header": "Kayıtlı Yapay Zeka Ajanları & Devre Kesici Durumu",
        "status_active": "🟢 AKTİF",
        "status_suspended": "🔴 ASKIYA ALINDI",
        "daily_spend": "Günlük Harcama",
        "unsuspend_btn": "🔓 Ajanın Askısını Kaldır",
        "unsuspend_ok": "Ajan başarıyla yeniden aktifleştirildi.",
        "logs_header": "Gerçek Zamanlı FinOps & Güvenlik Denetim Kayıtları",
        "filter_decision": "Karar Durumuna Göre Filtrele",
        "all_decisions": "TÜMÜ",
        "download_csv": "⬇️ FinOps Denetim Raporunu İndir (CSV)",
        "chart_title": "Geçit Karar Dağılımı",
        "no_creds": "Test kimlik bilgileri üretmek için önce sol menüden 'Demo Şirket & Ajan Oluştur' butonuna tıklayın.",
        "conn_err": "FastAPI sunucusuna ulaşılamıyor. Uvicorn veya Docker servisinin çalıştığından emin olun.",
    },
}
if "ui_lang" not in st.session_state:
    st.session_state["ui_lang"] = "en"

with st.sidebar:
    current_lang = st.session_state["ui_lang"]
    selected_lang = st.selectbox(
        TEXTS[current_lang]["lang_label"],
        options=["en", "tr"],
        format_func=lambda x: TEXTS[current_lang]["stay_en"] if x == "en" else TEXTS[current_lang]["switch_to_tr"],
        index=0 if current_lang == "en" else 1,
    )
    if selected_lang != current_lang:
        st.session_state["ui_lang"] = selected_lang
        st.rerun()

    t = TEXTS[st.session_state["ui_lang"]]
    st.divider()
    st.subheader(t["sidebar_setup"])
    base_url = st.text_input(t["api_url"], value=API_BASE_URL)
    admin_key = st.text_input(t["admin_key"], value=DEFAULT_ADMIN_KEY, type="password")
    headers = {"X-Admin-Key": admin_key}

    if st.button(t["bootstrap_btn"], use_container_width=True, type="primary"):
        try:
            resp = requests.post(f"{base_url}/api/v1/demo/bootstrap", headers=headers, timeout=5)
            if resp.status_code == 200:
                st.session_state["demo_creds"] = resp.json()
                st.success(t["bootstrap_ok"])
            else:
                st.error(resp.text)
        except requests.RequestException:
            st.error(t["conn_err"])

    selected_tenant_id = None
    try:
        t_resp = requests.get(f"{base_url}/api/v1/tenants", headers=headers, timeout=5)
        if t_resp.status_code == 200 and t_resp.json():
            tenant_map = {t["all_tenants"]: None}
            for item in t_resp.json():
                tenant_map[f"{item['name']} ({item['id'][:8]})"] = item["id"]
            chosen_label = st.selectbox(t["tenant_filter"], options=list(tenant_map.keys()))
            selected_tenant_id = tenant_map[chosen_label]
    except requests.RequestException:
        pass

    if "demo_creds" in st.session_state:
        creds = st.session_state["demo_creds"]
        st.info(f"**{t['active_creds']}**\n\nTenant: `{creds['tenant_id'][:8]}...`\n\nAgent: `{creds['agent_id'][:8]}...`")

st.title(t["title"])
st.caption(t["subtitle"])

summary_data = None
query_params = {"tenant_id": selected_tenant_id} if selected_tenant_id else {}
try:
    s_resp = requests.get(f"{base_url}/api/v1/analytics/summary", headers=headers, params=query_params, timeout=5)
    if s_resp.status_code == 200:
        summary_data = s_resp.json()
except requests.RequestException:
    st.warning(t["conn_err"])

if summary_data:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(t["kpi_calls"], summary_data["total_calls"])
    c2.metric(t["kpi_blocked"], f"{summary_data['blocked_calls']} ({summary_data['loop_blocks']} loops)")
    c3.metric(t["kpi_spend"], f"${summary_data['total_spend_usd']:.5f}")
    c4.metric(t["kpi_savings"], f"${summary_data['estimated_savings_usd']:.4f}")

tab1, tab2, tab3 = st.tabs([t["tab_sim"], t["tab_agents"], t["tab_logs"]])


def _send_gate_request(sql_text: str, tool_name: str = "run_sql_query") -> dict:
    creds = st.session_state["demo_creds"]
    payload = {
        "tenant_api_key": creds["tenant_api_key"],
        "agent_token": creds["agent_token"],
        "tool_name": tool_name,
        "mcp_method_type": "tool",
        "sql_query": sql_text,
    }
    res = requests.post(f"{base_url}/api/v1/gate/evaluate", json=payload, timeout=5)
    return res.json()


with tab1:
    st.subheader(t["sim_header"])
    st.write(t["sim_desc"])

    if "demo_creds" not in st.session_state:
        st.warning(t["no_creds"])
    else:
        b1, b2, b3, b4 = st.columns(4)
        triggered = False
        if b1.button(t["btn_safe"], use_container_width=True):
            st.session_state["last_sim"] = [_send_gate_request("SELECT id, region, amount FROM sales_orders WHERE status = 'completed'")]
            triggered = True
        if b2.button(t["btn_table"], use_container_width=True):
            st.session_state["last_sim"] = [_send_gate_request("SELECT * FROM payroll WHERE id > 0")]
            triggered = True
        if b3.button(t["btn_scan"], use_container_width=True):
            st.session_state["last_sim"] = [_send_gate_request("SELECT * FROM sales_orders")]
            triggered = True
        if b4.button(t["btn_loop"], use_container_width=True):
            st.session_state["last_sim"] = [
                _send_gate_request("SELECT region FROM sales_orders WHERE id = 1") for _ in range(6)
            ]
            triggered = True

        custom_q = st.text_input(t["custom_sql"], value="SELECT region, amount FROM sales_orders WHERE amount > 1000")
        if st.button(t["btn_custom"]):
            st.session_state["last_sim"] = [_send_gate_request(custom_q)]
            triggered = True

        if triggered:
            st.rerun()

        if "last_sim" in st.session_state:
            for idx, item in enumerate(st.session_state["last_sim"], start=1):
                if item.get("allowed"):
                    msg = t["sim_allowed"].format(cost=item.get("estimated_cost_usd"), sql=item.get("rewritten_sql"))
                    st.success(f"#{idx} {msg}")
                else:
                    msg = t["sim_blocked"].format(decision=item.get("decision"), reason=item.get("block_reason"))
                    st.error(f"#{idx} {msg}")
with tab2:
    st.subheader(t["agents_header"])
    if summary_data and summary_data.get("agents"):
        for ag in summary_data["agents"]:
            col_a, col_b, col_c = st.columns([3, 3, 1])
            badge = t["status_suspended"] if ag["is_suspended"] else t["status_active"]
            col_a.text(f"{ag['agent_name']} ({ag['framework']}) — {badge}")
            if ag.get("suspension_reason"):
                col_a.caption(ag["suspension_reason"])

            spent = float(ag["current_day_spend_usd"])
            budget = max(float(ag["daily_budget_usd"]), 0.0001)
            ratio = min(spent / budget, 1.0)
            col_b.write(f"{t['daily_spend']}: `${spent:.5f}` / `${budget:.2f}`")
            col_b.progress(ratio)

            if ag["is_suspended"]:
                if col_c.button(t["unsuspend_btn"], key=f"unsusp_{ag['id']}"):
                    requests.post(f"{base_url}/api/v1/agents/{ag['id']}/unsuspend", headers=headers, timeout=5)
                    st.success(t["unsuspend_ok"])
                    st.rerun()

with tab3:
    st.subheader(t["logs_header"])
    decision_filter = st.selectbox(
        t["filter_decision"],
        options=[t["all_decisions"], "ALLOWED", "BLOCKED_POLICY", "BLOCKED_LOOP", "BLOCKED_BUDGET", "BLOCKED_SUSPENDED"],
    )
    log_params: dict[str, str] = {k: str(v) for k, v in query_params.items() if v is not None}
    if decision_filter != t["all_decisions"]:
        log_params["decision"] = decision_filter

    try:
        l_resp = requests.get(f"{base_url}/api/v1/audit-logs", headers=headers, params=log_params, timeout=5)
        if l_resp.status_code == 200 and l_resp.json():
            df = pd.DataFrame(l_resp.json())
            fig = px.pie(df, names="decision", title=t["chart_title"], hole=0.4)
            st.plotly_chart(fig, use_container_width=True)
            st.download_button(
                label=t["download_csv"],
                data=df.to_csv(index=False).encode("utf-8"),
                file_name="agentgate_audit_logs.csv",
                mime="text/csv",
            )
            st.dataframe(df, use_container_width=True)
    except requests.RequestException:
        st.warning(t["conn_err"])
