import streamlit as st
import duckdb
import requests
import json
import re
import os
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv

# Load configurations
load_dotenv()

# ==========================================
# 1. CORE CONFIGURATION
# ==========================================
DB_PATH = '/media/samil/hdd/pythonfiles/itgm/itgm_superset_bot/isletmeler.duckdb'
OLLAMA_API_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "hf.co/DevQuasar/Trendyol.Trendyol-LLM-8B-T1-GGUF:Q4_K_M"
SUPERSET_URL = os.getenv("SUPERSET_URL", "http://localhost:8088")

# Exact Metadata based on DESCRIBE isletmeler
COLUMN_METADATA = {
    "ILADI": "Şehir adı. DİKKAT: Veride kelimelerin sonunda çok fazla boşluk vardır. Daima 'TRIM(ILADI) ILIKE '%SEHIR%'' kullan.",
    "ILKODU": "İl plaka kodu (Örn: '01', '34'). Tip: VARCHAR.",
    "FAALIYETDURUM": "İşletme Durumu. 'FAAL' = Aktif/Açık, 'TERK' = Kapalı/Terk.",
    "UNVAN": "İşletme adı / Ticari ünvan.",
    "FAALIYETADI": "İş kolu tanımı (Örn: Bakkal, Berber, Lokanta). 'ILIKE %...%' kullan.",
    "FAALIYETKOD": "NACE kodu.",
    "ILCEADI": "İlçe adı.",
    "ISO_CODE": "Şehir ISO kodu (Örn: TR-01)."
}

def ask_ai(user_question, schema_str):
    """Sends the prompt to Trendyol-LLM and extracts reasoning + SQL."""
    metadata_info = "\n".join([f"- {k}: {v}" for k, v in COLUMN_METADATA.items()])
    
    prompt = f"""
    Sen T.C. Ticaret Bakanlığı National BI Portal için SQL Analistisin. 
    GÖREV: Kullanıcı sorusunu DuckDB SQL'e çevir.
    
    [VERİTABANI ŞEMASI]
    Tablo: isletmeler
    Kolonlar: {schema_str}
    
    [KOLON KURALLARI]
    {metadata_info}
    
    [YAZIM KURALLARI - KRİTİK]
    1. Şehir filtrelerinde 'TRIM(ILADI) ILIKE '%ADANA%'' formatını kullan.
    2. 'Bakkal' gibi iş kolları için 'FAALIYETADI ILIKE '%BAKKAL%'' kullan.
    3. 'Kaç tane' sorularında 'COUNT(*)' kullan.
    4. Yanıt formatın:
    AKIL YÜRÜTME: <adım adım düşünce>
    SORGU: <sadece sql>
    
    Soru: "{user_question}"
    """

    payload = {
        "model": MODEL_NAME, "prompt": prompt, "stream": False,
        "options": {"temperature": 0.1, "num_ctx": 4096}
    }

    try:
        print(f"--- SORGULANIYOR: {user_question} ---")
        # Increased timeout to 180s
        response = requests.post(OLLAMA_API_URL, json=payload, timeout=180)
        full_text = response.json().get('response', '')
        
        thoughts = "Düşünce süreci çıkarılamadı."
        sql = ""
        
        if "AKIL YÜRÜTME:" in full_text and "SORGU:" in full_text:
            parts = full_text.split("SORGU:")
            thoughts = parts[0].replace("AKIL YÜRÜTME:", "").strip()
            sql = parts[1].strip()
        elif "SELECT" in full_text.upper():
            idx = full_text.upper().find("SELECT")
            thoughts = full_text[:idx].strip()
            sql = full_text[idx:].strip()
        else:
            thoughts = "Format hatası."
            sql = full_text

        sql = re.sub(r'```sql|```', '', sql).strip()
        sql = sql.rstrip(';')
        
        return thoughts, sql, full_text
    except Exception as e:
        error_msg = str(e)
        if "timeout" in error_msg.lower():
            error_msg = "Model yanıt süresi aşıldı (Timeout). Lütfen daha kısa bir soru deneyin."
        return "Hata", None, error_msg

# Ministry Brand Colors
PRIMARY_RED = "#E30A17"
SECONDARY_WHITE = "#FFFFFF"
DARK_NAVY = "#1B1E23"

# ==========================================
# 2. PERFORMANCE & SINGLETONS
# ==========================================

@st.cache_resource
def get_db_connection():
    """Singleton connection to DuckDB."""
    return duckdb.connect(DB_PATH, read_only=True)

def check_system_status():
    """Checks if external dependencies are responsive."""
    status = {"Ollama": "🔴 Offline", "Superset": "🔴 Offline"}
    try:
        requests.get(OLLAMA_API_URL.replace("/generate", "/tags"), timeout=2)
        status["Ollama"] = "🟢 Online"
    except: pass
    try:
        requests.get(SUPERSET_URL, timeout=2)
        status["Superset"] = "🟢 Online"
    except: pass
    return status

def get_db_schema():
    con = get_db_connection()
    df_schema = con.execute("DESCRIBE isletmeler").df()
    # Filter to most relevant columns to save context window
    important_cols = ["ILADI", "ILKODU", "FAALIYETDURUM", "UNVAN", "FAALIYETADI", "FAALIYETKOD", "ILCEADI", "ISO_CODE"]
    cols = [f"{row['column_name']} ({row['column_type']})" for _, row in df_schema.iterrows() if row['column_name'] in important_cols]
    return ", ".join(cols)

# ==========================================
# 3. AI & LOGIC
# ==========================================

st.set_page_config(
    page_title="T.C. Ticaret Bakanlığı ITGM Superset Bot | Ulusal Veri Portalı",
    page_icon="🇹🇷",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Professional CSS Injection
st.markdown(f"""
<style>
    .stApp {{ background-color: #F8F9FA; }}
    [data-testid="stSidebar"] {{ background-color: {DARK_NAVY}; color: white; }}
    .portal-header {{
        background: linear-gradient(90deg, {PRIMARY_RED} 0%, #B00812 100%);
        padding: 2rem;
        border-radius: 0.5rem;
        color: white;
        text-align: left;
        margin-bottom: 2rem;
        border-left: 10px solid #FFD700;
        box-shadow: 0 4px 15px rgba(0,0,0,0.1);
    }}
    .status-card {{
        background: rgba(255,255,255,0.05);
        padding: 10px;
        border-radius: 5px;
        margin-bottom: 10px;
        border: 1px solid rgba(255,255,255,0.1);
    }}
</style>
""", unsafe_allow_html=True)

# Sidebar: System Status
with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/thumb/6/6f/Emblem_of_the_Ministry_of_Trade_%28Turkey%29.svg/1024px-Emblem_of_the_Ministry_of_Trade_%28Turkey%29.svg.png", width=100)
    st.markdown("### ULUSAL VERİ PORTALI")
    st.divider()
    
    st.markdown("#### 📂 Sistem Durumu")
    statuses = check_system_status()
    for service, stat in statuses.items():
        st.markdown(f"<div class='status-card'>{service}: {stat}</div>", unsafe_allow_html=True)
    
    st.divider()
    debug_mode = st.toggle("Geliştirici (Debug) Modu", value=True)
    if st.button("Sohbeti Temizle", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# Main Header
st.markdown(f"""
<div class="portal-header">
    <div style="display:flex; align-items:center;">
        <div style="flex:1;">
            <h1 style='margin:0; font-size: 2.2rem;'>T.C. TİCARET BAKANLIĞI</h1>
            <h2 style='margin:0; font-size: 1.2rem; opacity: 0.9;'>ITGM Superset Bot: Ulusal İşletme Veri ve Karar Destek Sistemi</h2>
        </div>
        <div style="text-align:right;">
            <p style='margin:0; font-weight:bold;'>2.5 Milyon+ Kayıt</p>
            <p style='margin:0; opacity: 0.8;'>Model: {MODEL_NAME.split('/')[-1]}</p>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# Initial State
if "messages" not in st.session_state:
    st.session_state.messages = []
if "schema" not in st.session_state:
    st.session_state.schema = get_db_schema()

# Main Interface Tabs
tab_chat, tab_map, tab_docs = st.tabs(["💬 Yapay Zeka Sorgulama", "🗺️ Coğrafi Analiz (Deck.gl)", "📝 Bilgi Portalı"])

with tab_chat:
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if debug_mode and "raw_response" in message:
                with st.expander("🛠️ RAW DATA (DEBUG)", expanded=False):
                    st.text(message["raw_response"])
            if "thoughts" in message and message["thoughts"]:
                st.info(f"🧠 **Akıl Yürütme:**\n\n{message['thoughts']}")
            if "sql" in message and message["sql"]:
                st.code(message["sql"], language="sql")
            if "df" in message:
                st.dataframe(message["df"], use_container_width=True)

    if user_query := st.chat_input("Bakanlık veritabanında sorgulama yapın..."):
        st.session_state.messages.append({"role": "user", "content": user_query})
        with st.chat_message("user"):
            st.markdown(user_query)

        with st.chat_message("assistant"):
            with st.status("🔍 İşlem Başlatıldı...", expanded=True) as status:
                st.write("🤖 Ollama modeline bağlanılıyor...")
                thoughts, sql, raw_response = ask_ai(user_query, st.session_state.schema)
                
                if debug_mode:
                    with st.expander("🛠️ OLLAMA HAM YANIT", expanded=False):
                        st.code(raw_response or "YANIT BOŞ")
                
                st.info(f"🧠 **Modelin Akıl Yürütme Süreci:**\n\n{thoughts}")
                
                if sql:
                    st.write("💾 SQL Sorgusu yürütülüyor...")
                    st.code(sql, language="sql")
                    
                    try:
                        con = get_db_connection()
                        df = con.execute(sql).df()
                        
                        st.write("📊 Sonuçlar düzenleniyor...")
                        if not df.empty:
                            st.dataframe(df, use_container_width=True)
                        else:
                            st.warning("Bu filtrelerle kayıt bulunamadı (Veritabanında Adana için bakkal kaydı FAAL durumda olmayabilir veya isimler farklıdır).")
                        
                        # Trigger Map logic
                        cities = ["ANKARA", "İSTANBUL", "İZMİR", "ADANA"]
                        detected_city = None
                        
                        # Check for global queries
                        if any(k in user_query.upper() for k in ["İLLER", "TÜRKİYE", "GENEL", "HARİTA"]):
                            detected_city = "TÜRKİYE"
                        else:
                            # Check for specific cities
                            for city in cities:
                                if city in user_query.upper():
                                    detected_city = city
                                    break
                        
                        if detected_city:
                            st.success(f"💡 {detected_city} için Superset görselleştirmeleri hazırlandı.")
                            st.session_state.active_city = detected_city
                            st.info("👆 **Haritayı görmek için yukarıdaki '🗺️ Coğrafi Analiz' sekmesine tıklayın!**")
                        
                        status.update(label="✅ İşlem Tamamlandı", state="complete", expanded=False)
                        st.session_state.messages.append({
                            "role": "assistant", "content": f"Sorgu başarıyla tamamlandı. Harita verisi '{detected_city or 'Genel'}' olarak güncellendi.",
                            "thoughts": thoughts, "sql": sql, "df": df, "raw_response": raw_response
                        })
                    except Exception as e:
                        st.error(f"❌ SQL Hatası: {e}")
                        status.update(label="❌ Hata", state="error")
                else:
                    st.error("❌ SQL üretilemedi.")
                    status.update(label="❌ Format Hatası", state="error")

with tab_map:
    st.subheader("🌐 Superset Coğrafi Yoğunluk Analizi")
    active_city = st.session_state.get("active_city", "TÜRKİYE")
    st.info(f"📍 Aktif Harita Filtresi: **{active_city}**")
    
    # Simple IFrame for now (Placeholder for SDK)
    superset_map_urls = {
        "TÜRKİYE": f"{SUPERSET_URL}/superset/dashboard/1/?standalone=1",
        "ANKARA": f"{SUPERSET_URL}/superset/dashboard/1/?standalone=1&preselect_filters=%7B%221%22%3A%7B%22ILADI%22%3A%5B%22ANKARA%22%5D%7D%7D",
        "ADANA": f"{SUPERSET_URL}/superset/dashboard/1/?standalone=1&preselect_filters=%7B%221%22%3A%7B%22ILADI%22%3A%5B%22ADANA%22%5D%7D%7D",
        "İZMİR": f"{SUPERSET_URL}/superset/dashboard/1/?standalone=1&preselect_filters=%7B%221%22%3A%7B%22ILADI%22%3A%5B%22İZMİR%22%5D%7D%7D"
    }
    
    viz_url = superset_map_urls.get(active_city, superset_map_urls["TÜRKİYE"])
    
    st.components.v1.iframe(viz_url, height=800, scrolling=True)
    st.link_button("🔥 Superset'te Tam Ekran Aç", viz_url, use_container_width=True)

with tab_docs:
    st.markdown("""
    ### 📖 Bilgi Portalı
    - **Veri Kaynağı**: T.C. Ticaret Bakanlığı İşletme Havuzu
    - **Teknoloji**: DuckDB (Analitik Motor) + Ollama (Yapay Zeka) + Superset (Görselleştirme)
    - **Görselleştirme**: Deck.gl Hexagon katmanları ile 2.5m kayıt anlık taranır.
    """)

# Periodic Background Tasks (None for this demo)
