import duckdb
import requests
import json
import re

# ==========================================
# 1. CONFIGURATION
# ==========================================
DB_PATH = '/media/samil/hdd/pythonfiles/itgm/itgm_superset_bot/isletmeler.duckdb'
OLLAMA_API_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "hf.co/DevQuasar/Trendyol.Trendyol-LLM-8B-T1-GGUF:Q4_K_M"

# ==========================================
# 2. DATA DICTIONARY (Metadata for the AI)
# ==========================================
# This tells the AI what columns actually mean and how to query them.
COLUMN_METADATA = {
    "ILADI": "Şehir adı. ÖNEMLİ: Veride çok fazla boşluk karakteri vardır. Daima ILIKE '%SEHIR%' formatını kullan.",
    "ILKODU": "İl plaka kodu (1-81). Örn: Ankara=6, İstanbul=34.",
    "FT": "İşletme Durumu. 'FAAL' = Aktif/Açık işletme, 'TERK' = Kapalı işletme.",
    "UNVAN": "İşletme adı / Ticari ünvan.",
    "FAALIYETADI": "İş kolu tanımı (Örn: Bakkal, Berber, Lokanta).",
    "FAALIYETKOD": "NACE kodu (Altı haneli ekonomik faaliyet kodu).",
    "ISEBASLAMATARIHI": "İşletmenin açılış tarihi (Format: YYYY-MM-DD).",
    "ILCEADI": "İlçe adı.",
    "SIRKETTURU": "Şirket tipi (Örn: LİMİTED ŞİRKET, ANONİM ŞİRKET).",
    "ISO_CODE": "Şehir ISO kodu (Örn: TR-34)."
}

# ==========================================
# 3. CORE FUNCTIONS
# ==========================================

def get_db_schema():
    """Retrieves the DuckDB table schema to inform the AI."""
    try:
        con = duckdb.connect(DB_PATH)
        df_schema = con.execute("DESCRIBE isletmeler").df()
        con.close()
        # Create a simple string of columns and their types
        cols = [f"{row['column_name']} ({row['column_type']})" for _, row in df_schema.iterrows()]
        return ", ".join(cols)
    except Exception as e:
        print(f"❌ Veritabanı Şeması Okunamadı: {e}")
        return ""

def clean_sql_output(raw_text):
    """Cleans the AI output to extract only the SQL code."""
    # Remove markdown code blocks if present
    sql = re.sub(r'```sql|```', '', raw_text).strip()
    # Remove any leading/trailing explanations the model might add
    if "SELECT" in sql.upper():
        sql = sql[sql.upper().find("SELECT"):]
    # Remove trailing semicolons for consistency
    sql = sql.rstrip(';')
    return sql

def ask_ai(user_question, schema_str):
    """Sends the prompt to Trendyol-LLM via Ollama with fixed substitution rules."""
    
    metadata_info = "\n".join([f"- {k}: {v}" for k, v in COLUMN_METADATA.items()])
    
    prompt = f"""
    Sen T.C. Ticaret Bakanlığı için çalışan bir SQL Veri Analistisin. 
    Görevin, kullanıcının sorduğu Türkçe soruları DuckDB SQL diline çevirmektir.

    [VERİTABANI ŞEMASI]
    Tablo Adı: isletmeler
    Kolonlar: {schema_str}

    [KOLON ANLAMLARI]
    {metadata_info}

    [SQL YAZIM KURALLARI - ÇOK ÖNEMLİ]
    1. ŞEHİR FİLTRESİ: Bir şehir sorulduğunda, o şehri 'ILIKE' ve '%' işaretleri arasına yaz.
       - Örnek: Soru "Ankara" diyorsa -> ILADI ILIKE '%ANKARA%'
       - Örnek: Soru "İzmir" diyorsa -> ILADI ILIKE '%İZMİR%'
    2. AKTİF/KAPALI DURUMU: 
       - "Aktif", "Açık", "Faal" deniliyorsa: FT = 'FAAL'
       - "Kapalı", "Terk" deniliyorsa: FT = 'TERK'
    3. SEKTÖR/İŞ KOLU: 'FAALIYETADI' kolonunda 'ILIKE' ile ara.
       - Örnek: "Berber" diyorsa -> FAALIYETADI ILIKE '%BERBER%'
    4. Sadece SQL kodunu döndür. Açıklama yapma.

    KULLANICI SORUSU: "{user_question}"

    SQL SORGUSU:
    """

    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.0,
            "num_ctx": 4096,
            "num_thread": 4
        }
    }

    try:
        response = requests.post(OLLAMA_API_URL, json=payload, timeout=120)
        response.raise_for_status()
        raw_ai_response = response.json().get('response', '')
        return clean_sql_output(raw_ai_response)
    except Exception as e:
        print(f"⚠️ Hata: {e}")
        return None

# ==========================================
# 4. INTERACTIVE INTERFACE
# ==========================================

if __name__ == "__main__":
    print("================================================================")
    print("🤖 T.C. TİCARET BAKANLIĞI - VİZBOT AI KÖPRÜSÜ BAŞLATILDI")
    print(f"🧠 Model: {MODEL_NAME}")
    print(f"📂 Veritabanı: {DB_PATH}")
    print("================================================================")

    # Load schema once
    schema = get_db_schema()
    if not schema:
        exit()

    print("✅ Sistem Hazır. Sorularınızı sorabilirsiniz.")

    while True:
        user_input = input("\n📝 Soru (Çıkış: 'exit'): ")
        
        if user_input.lower() in ['exit', 'quit', 'çıkış', 'cikis']:
            print("👋 Görüşmek üzere!")
            break
        
        if not user_input.strip():
            continue

        print("🤔 Düşünüyor...")
        generated_sql = ask_ai(user_input, schema)
        
        if generated_sql:
            print(f"\n💻 ÜRETİLEN SQL:\n{generated_sql}\n")
            
            try:
                con = duckdb.connect(DB_PATH)
                results = con.execute(generated_sql).df()
                con.close()
                
                print("📊 SONUÇLAR:")
                if results.empty:
                    print("Sonuç bulunamadı.")
                else:
                    print(results.head(10)) # İlk 10 satırı göster
                    print(f"\n(Toplam: {len(results)} satır bulundu)")
            except Exception as e:
                print(f"❌ SQL Yürütme Hatası: {e}")
        else:
            print("❌ AI sorgu üretemedi.")