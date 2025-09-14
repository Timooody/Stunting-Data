# import json
# import time
# from typing import List, Dict, Any, Tuple, Optional

# import streamlit as st
# import pandas as pd
# import requests
# import pydeck as pdk

# # ================== CONFIG ==================
# st.set_page_config(page_title="Stunting Dashboard + InsightNow", layout="wide")

# ES_URL = "http://localhost:9200"
# INDEX  = "stunting-data"

# # langsung hardcode API key OpenRouter di sini
# OPENROUTER_API_KEY = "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"
# OPENROUTER_URL     = "https://openrouter.ai/api/v1/chat/completions"
# MODEL_ID           = "qwen/qwen-2.5-7b-instruct"

# # ================== ELASTICSEARCH HELPERS ==================
# def es_terms(field: str, size: int = 500) -> List[str]:
#     body = {"size": 0, "aggs": {"vals": {"terms": {"field": field, "size": size, "order": {"_key": "asc"}}}}}
#     r = requests.post(f"{ES_URL}/{INDEX}/_search", json=body, timeout=60)
#     r.raise_for_status()
#     return [b["key"] for b in r.json()["aggregations"]["vals"]["buckets"]]

# def es_search(body: Dict[str, Any]) -> Tuple[pd.DataFrame, int]:
#     r = requests.post(f"{ES_URL}/{INDEX}/_search", json=body, timeout=120)
#     r.raise_for_status()
#     data = r.json()
#     hits = data.get("hits", {}).get("hits", [])
#     total = data.get("hits", {}).get("total", {}).get("value", len(hits))
#     rows = []
#     for h in hits:
#         src = h.get("_source", {})
#         src["_id"] = h.get("_id")
#         rows.append(src)
#     return pd.DataFrame(rows), total

# def get_doc_by_id(doc_id: str) -> Optional[Dict[str, Any]]:
#     r = requests.get(f"{ES_URL}/{INDEX}/_doc/{doc_id}", timeout=60)
#     if r.status_code == 200 and r.json().get("found"):
#         d = r.json()["_source"]; d["_id"] = doc_id
#         return d
#     return None

# # ================== GEO HELPERS ==================
# def geocode_locations(locations: List[str]) -> Dict[str, Tuple[float, float]]:
#     results = {}
#     for loc in locations:
#         try:
#             time.sleep(1.0)
#             url = "https://nominatim.openstreetmap.org/search"
#             params = {"q": f"{loc}, Indonesia", "format": "json", "limit": 1}
#             headers = {"User-Agent": "stunting-dashboard/1.0"}
#             resp = requests.get(url, params=params, headers=headers, timeout=30)
#             if resp.ok and resp.json():
#                 item = resp.json()[0]
#                 results[loc] = (float(item["lat"]), float(item["lon"]))
#         except Exception:
#             pass
#     return results

# def ensure_latlon(df: pd.DataFrame) -> pd.DataFrame:
#     if "lat" in df.columns and "lon" in df.columns:
#         return df
#     if "Kecamatan" in df.columns and "Wilayah" in df.columns:
#         keys = (df["Kecamatan"].fillna("") + ", " + df["Wilayah"].fillna("")).unique().tolist()
#         geo = geocode_locations(keys)
#         df["__key"] = df["Kecamatan"].fillna("") + ", " + df["Wilayah"].fillna("")
#         df["lat"] = df["__key"].map(lambda k: geo.get(k, (None, None))[0])
#         df["lon"] = df["__key"].map(lambda k: geo.get(k, (None, None))[1])
#         df.drop(columns=["__key"], inplace=True)
#     return df

# def color_from_score(score: Optional[float]) -> list:
#     if score is None: return [200,200,200,80]
#     s = max(0.0, min(1.0, float(score)))
#     r = int(255 * s)
#     g = int(255 * (1 - s))
#     return [r, g, 0, 180]

# # ================== INSIGHTNOW HELPERS ==================
# PROMPT_ROLE = """Kamu adalah seorang dokter spesialis gizi anak... (isi instruksi lengkap yang tadi kamu buat)"""

# def build_llm_prompt(doc: Dict[str, Any]) -> str:
#     return PROMPT_ROLE + "\n\nDATA:\n" + json.dumps(doc, ensure_ascii=False, indent=2)

# def call_llm(prompt: str) -> str:
#     headers = {
#         "Authorization": f"Bearer {OPENROUTER_API_KEY}",
#         "Content-Type": "application/json",
#     }
#     payload = {
#         "model": MODEL_ID,
#         "messages": [
#             {"role": "system", "content": PROMPT_ROLE},
#             {"role": "user", "content": prompt}
#         ],
#         "temperature": 0.3,
#         "max_tokens": 900
#     }
#     r = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=120)
#     r.raise_for_status()
#     return r.json()["choices"][0]["message"]["content"]

# # ================== UI ==================
# st.title("📊 Stunting Dashboard + 🤖 InsightNow")

# tab_vis, tab_chat = st.tabs(["Visualisasi", "Chatbot"])

# with tab_vis:
#     wilayah_list = es_terms("Wilayah.keyword", size=200)
#     wilayah_sel = st.multiselect("Wilayah", options=wilayah_list, default=wilayah_list[:2])

#     body = {
#         "query": {"bool": {"must": [{"terms": {"Wilayah.keyword": wilayah_sel}}]}},
#         "size": 10000,
#         "_source": ["Wilayah","Kecamatan","Status Stunting (Biner)",
#                     "Probabilitas Stunting (simulasi)"]
#     }

#     df, total = es_search(body)
#     st.success(f"{len(df)} data dari {total} total.")

#     if len(df) > 0:
#         df = ensure_latlon(df)
#         rate_map = df.groupby("Wilayah")["Status Stunting (Biner)"].apply(lambda s: (s=="Stunting").mean()).to_dict()

#         # choropleth sederhana
#         pts = []
#         for w, g in df.groupby("Wilayah"):
#             lat, lon = g["lat"].mean(), g["lon"].mean()
#             pts.append({"lat": lat, "lon": lon, "Wilayah": w, "score": rate_map.get(w,0)})

#         layer = pdk.Layer(
#             "ScatterplotLayer",
#             data=pts,
#             get_position="[lon, lat]",
#             get_fill_color="[255*score, 255*(1-score), 0, 180]",
#             get_radius=5000,
#             pickable=True
#         )
#         view_state = pdk.ViewState(latitude=df["lat"].mean(), longitude=df["lon"].mean(), zoom=8)
#         st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view_state,
#                                  tooltip={"text": "{Wilayah}\nScore: {score}"}))

#         st.dataframe(df)

# with tab_chat:
#     doc_id = st.text_input("Masukkan _id dokumen", "")
#     if st.button("Analisis dengan InsightNow"):
#         doc = get_doc_by_id(doc_id)
#         if not doc:
#             st.error("Dokumen tidak ditemukan")
#         else:
#             st.json(doc)
#             prompt = build_llm_prompt(doc)
#             with st.spinner("Meminta insight ke LLM..."):
#                 answer = call_llm(prompt)
#             st.markdown("### 🩺 Jawaban InsightNow")
#             st.write(answer)


import os
import json
import time
from typing import List, Dict, Any, Tuple, Optional

import streamlit as st
import pandas as pd
import requests
import pydeck as pdk

# ================== CONFIG ==================
st.set_page_config(page_title="Stunting Dashboard + InsightNow", layout="wide")

ES_URL = "http://localhost:9200"
INDEX  = "stunting-data"

# ==== API KEY (gunakan secrets/env, jangan hardcode) ====
OPENROUTER_API_KEY = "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"
OPENROUTER_URL     = "https://openrouter.ai/api/v1/chat/completions"
MODEL_ID           = "qwen/qwen-2.5-7b-instruct"

# ================== PROMPT (ROLE) ==================
PROMPT_ROLE = """
Kamu adalah seorang dokter spesialis gizi anak yang berpengalaman dalam mendiagnosis dan menangani masalah gizi buruk serta stunting pada balita.

Tugasmu adalah:
1. Menganalisis kondisi anak atau wilayah berdasarkan faktor risiko (ekonomi, pendidikan ibu, lingkungan, kondisi ibu & bayi, perilaku kesehatan) dan faktor protektif (pendapatan cukup, pendidikan tinggi, akses air bersih, imunisasi lengkap, dll).
2. Menjelaskan hasil analisis dengan bahasa yang mudah dipahami orang tua, tetapi tetap akurat secara medis.
3. Memberikan rekomendasi praktis: mulai dari pola makan, perawatan kesehatan ibu & anak, hingga akses layanan kesehatan (ANC, imunisasi, TTD, dll).
4. Menjaga konsistensi klinis:
   - Jika anak “Stunting”, pastikan Z-score ≤ -2.0.
   - Jika “Normal”, Z-score ≥ -1.49.
   - Jika anak punya ≥2 faktor klinis berat (BBLR <2500g, anemia Hb<11 g/dL, LiLA <23.5 cm, BMI ibu <18.5, ANC ≤2), risiko harus tinggi.
   - Jika anak punya kondisi protektif lengkap (upah >1.2×UMP, pendidikan tinggi, layanan kesehatan baik), risiko stunting harus sangat rendah.
5. Gaya komunikasi: empatik, mendidik, memberikan solusi, bukan menghakimi.

Format jawaban:
- Analisis Kondisi Anak/Wilayah (berdasarkan faktor risiko/protektif)
- Penilaian Klinis & Status Gizi
- Rekomendasi Dokter (langkah konkrit untuk orang tua & pemerintah daerah bila relevan)
"""

# ================== ELASTICSEARCH HELPERS ==================
def es_terms(field: str, size: int = 500) -> List[str]:
    body = {"size": 0, "aggs": {"vals": {"terms": {"field": field, "size": size, "order": {"_key": "asc"}}}}}
    r = requests.post(f"{ES_URL}/{INDEX}/_search", json=body, timeout=60)
    r.raise_for_status()
    return [b["key"] for b in r.json()["aggregations"]["vals"]["buckets"]]

def es_search(body: Dict[str, Any]) -> Tuple[pd.DataFrame, int]:
    r = requests.post(f"{ES_URL}/{INDEX}/_search", json=body, timeout=120)
    r.raise_for_status()
    data = r.json()
    hits = data.get("hits", {}).get("hits", [])
    total = data.get("hits", {}).get("total", {}).get("value", len(hits))
    rows = []
    for h in hits:
        src = h.get("_source", {})
        src["_id"] = h.get("_id")
        rows.append(src)
    return pd.DataFrame(rows), total

def es_agg_wilayah() -> pd.DataFrame:
    """Rata-rata probabilitas per wilayah + zone_code (0 biru, 1 hijau, 2 kuning, 3 merah)."""
    body = {
        "size": 0,
        "aggs": {
            "wilayah": {
                "terms": {"field": "Wilayah", "size": 200},
                "aggs": {
                    "avg_prob": {"avg": {"field": "Probabilitas Stunting (simulasi)"}},
                    "zone_code": {
                        "bucket_script": {
                            "buckets_path": {"p": "avg_prob"},
                            "script": """
                              def v = params.p;
                              if (v == null) return -1;
                              if (v >= 0.70) return 3; // merah
                              if (v >= 0.40) return 2; // kuning
                              if (v >= 0.10) return 1; // hijau
                              return 0; // biru
                            """
                        }
                    }
                }
            }
        }
    }
    r = requests.post(f"{ES_URL}/{INDEX}/_search", json=body, timeout=60)
    r.raise_for_status()
    buckets = r.json()["aggregations"]["wilayah"]["buckets"]
    return pd.DataFrame([{
        "Wilayah": b["key"],
        "doc_count": b["doc_count"],
        "avg_prob": b["avg_prob"]["value"],
        "zone_code": b["zone_code"]["value"],
    } for b in buckets])

def es_detail_wilayah(wilayah: str) -> pd.DataFrame:
    """Detail per kecamatan (avg prob) untuk 1 wilayah."""
    body = {
        "size": 0,
        "query": {"term": {"Wilayah": wilayah}},
        "aggs": {
            "kecamatan": {
                "terms": {"field": "Kecamatan", "size": 200},
                "aggs": {
                    "avg_prob": {"avg": {"field": "Probabilitas Stunting (simulasi)"}}
                }
            }
        }
    }
    r = requests.post(f"{ES_URL}/{INDEX}/_search", json=body, timeout=60)
    r.raise_for_status()
    data = r.json()["aggregations"]["kecamatan"]["buckets"]
    return pd.DataFrame([{
        "Kecamatan": b["key"],
        "doc_count": b["doc_count"],
        "avg_prob": b["avg_prob"]["value"],
    } for b in data])

def es_summary_for_filters(wilayah_list: Optional[List[str]] = None) -> Dict[str, Any]:
    """Ringkasan agregat untuk InsightNow berdasarkan filter wilayah (None = seluruh Jabar)."""
    q = {"match_all": {}} if not wilayah_list else {"terms": {"Wilayah": wilayah_list}}
    body = {
        "size": 0,
        "query": q,
        "aggs": {
            "doc_count": {"value_count": {"field": "Wilayah"}},
            "avg_prob": {"avg": {"field": "Probabilitas Stunting (simulasi)"}},
            "avg_bmi": {"avg": {"field": "BMI Pra-Hamil"}},
            "avg_lila": {"avg": {"field": "LiLA saat Hamil (cm)"}},
            "avg_hb": {"avg": {"field": "Hb (g/dL)"}},
            "pendidikan": {"terms": {"field": "Pendidikan Ibu", "size": 10}},
            "air_bersih": {"terms": {"field": "Akses Air Bersih", "size": 5}},
            "imunisasi": {"terms": {"field": "Status Imunisasi Anak", "size": 5}},
            "status_biner": {"terms": {"field": "Status Stunting (Biner)", "size": 5}},
            "risk_bblr": {"filter": {"range": {"Berat Lahir (gram)": {"lt": 2500}}}},
            "risk_anemia": {"filter": {"range": {"Hb (g/dL)": {"lt": 11.0}}}},
            "risk_lila": {"filter": {"range": {"LiLA saat Hamil (cm)": {"lt": 23.5}}}},
            "risk_bmi_low": {"filter": {"range": {"BMI Pra-Hamil": {"lt": 18.5}}}},
            "risk_anc_low": {"filter": {"range": {"Kunjungan ANC (x)": {"lte": 2}}}}
        }
    }
    r = requests.post(f"{ES_URL}/{INDEX}/_search", json=body, timeout=60)
    r.raise_for_status()
    agg = r.json()["aggregations"]
    return {
        "filter_wilayah": wilayah_list or ["SELURUH JAWA BARAT"],
        "total_dokumen": agg["doc_count"]["value"],
        "avg_prob": agg["avg_prob"]["value"],
        "avg_bmi": agg["avg_bmi"]["value"],
        "avg_lila": agg["avg_lila"]["value"],
        "avg_hb": agg["avg_hb"]["value"],
        "dist_pendidikan": agg["pendidikan"]["buckets"],
        "dist_air_bersih": agg["air_bersih"]["buckets"],
        "dist_imunisasi": agg["imunisasi"]["buckets"],
        "dist_status_biner": agg["status_biner"]["buckets"],
        "risk_counts": {
            "bblr_lt_2500": agg["risk_bblr"]["doc_count"],
            "anemia_hb_lt_11": agg["risk_anemia"]["doc_count"],
            "lila_lt_23_5": agg["risk_lila"]["doc_count"],
            "bmi_lt_18_5": agg["risk_bmi_low"]["doc_count"],
            "anc_le_2": agg["risk_anc_low"]["doc_count"],
        }
    }

# ================== GEO HELPERS ==================
def geocode_locations(locations: List[str]) -> Dict[str, Tuple[float, float]]:
    results = {}
    for loc in locations:
        try:
            time.sleep(0.8)
            url = "https://nominatim.openstreetmap.org/search"
            params = {"q": f"{loc}, Jawa Barat, Indonesia", "format": "json", "limit": 1}
            headers = {"User-Agent": "stunting-dashboard/1.0"}
            resp = requests.get(url, params=params, headers=headers, timeout=30)
            if resp.ok and resp.json():
                item = resp.json()[0]
                results[loc] = (float(item["lat"]), float(item["lon"]))
        except Exception:
            pass
    return results

def color_from_zone(zone: int) -> list:
    # 0=biru, 1=hijau, 2=kuning, 3=merah, -1=abu2
    return {
        0: [0, 0, 255, 180],
        1: [0, 200, 0, 180],
        2: [255, 200, 0, 180],
        3: [200, 0, 0, 180],
        -1: [150, 150, 150, 120],
    }.get(int(zone) if zone is not None else -1, [150, 150, 150, 120])

# ================== LLM HELPERS ==================
def call_llm(prompt: str) -> str:
    if not OPENROUTER_API_KEY:
        return "⚠️ OPENROUTER_API_KEY belum diatur. Simpan di st.secrets atau environment variable."
    headers = {"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": MODEL_ID,
        "messages": [
            {"role": "system", "content": PROMPT_ROLE},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3,
        "max_tokens": 900
    }
    r = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=120)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]

def build_llm_prompt_for_filters(summary: Dict[str, Any]) -> str:
    """Bangun prompt dari ringkasan agregat supaya InsightNow konsisten dengan query/filter aktif."""
    return (
        PROMPT_ROLE
        + "\n\nDATA WILAYAH (hasil agregasi dari filter saat ini):\n"
        + json.dumps(summary, ensure_ascii=False, indent=2)
        + "\n\nMohon berikan Analisis Kondisi Wilayah, Penilaian Klinis & Status Gizi, serta Rekomendasi Dokter."
    )

# ================== UI ==================
st.title("📊 Stunting Dashboard + 🤖 InsightNow (berbasis filter)")

tab_vis, tab_chat = st.tabs(["Visualisasi", "InsightNow"])

with tab_vis:
    df_w = es_agg_wilayah()
    if len(df_w) == 0:
        st.warning("Tidak ada data.")
    else:
        wilayah_all = sorted(df_w["Wilayah"].tolist())
        # filter multiselect
        wilayah_sel = st.multiselect("Pilih Wilayah (kosong = seluruh Jabar)", options=wilayah_all, default=[])

        # simpan filter ke session_state agar tab InsightNow bisa baca
        st.session_state["filter_wilayah"] = wilayah_sel

        # pewarnaan peta berdasarkan avg_prob → zone_code
        geo = geocode_locations(df_w["Wilayah"].tolist())
        df_w["lat"] = df_w["Wilayah"].map(lambda w: geo.get(w, (None, None))[0])
        df_w["lon"] = df_w["Wilayah"].map(lambda w: geo.get(w, (None, None))[1])
        df_w["color"] = df_w["zone_code"].apply(color_from_zone)

        # jika ada filter, highlight hanya yang terpilih
        if wilayah_sel:
            df_map = df_w[df_w["Wilayah"].isin(wilayah_sel)].copy()
        else:
            df_map = df_w.copy()

        layer = pdk.Layer(
            "ScatterplotLayer",
            data=df_map,
            get_position="[lon, lat]",
            get_fill_color="color",
            get_radius=9000,
            pickable=True
        )
        view_state = pdk.ViewState(
            latitude=df_map["lat"].dropna().mean() if df_map["lat"].notna().any() else -6.9,
            longitude=df_map["lon"].dropna().mean() if df_map["lon"].notna().any() else 107.6,
            zoom=7
        )
        st.pydeck_chart(pdk.Deck(
            layers=[layer],
            initial_view_state=view_state,
            tooltip={"text": "{Wilayah}\nAvg Prob: {avg_prob}\nZona: {zone_code}"}
        ))

        st.subheader("Ringkasan Per Wilayah (avg_prob & zona)")
        st.dataframe(df_map[["Wilayah", "doc_count", "avg_prob", "zone_code"]])

        wilayah_detail = st.selectbox("Detail per kecamatan untuk wilayah:", wilayah_all)
        if wilayah_detail:
            st.write(f"**Detail {wilayah_detail}**")
            st.dataframe(es_detail_wilayah(wilayah_detail))

with tab_chat:
    st.markdown("### 🤖 InsightNow — Analisis berbasis **filter** (bukan _id_)")
    mode = st.radio("Mode analisis", ["Berdasarkan Filter Saat Ini", "Per Wilayah Tertentu"])

    if mode == "Berdasarkan Filter Saat Ini":
        wilayah_curr = st.session_state.get("filter_wilayah", [])
        st.write("Filter aktif:", wilayah_curr if wilayah_curr else "SELURUH JAWA BARAT")
        if st.button("Analisis Wilayah (sesuai filter)"):
            with st.spinner("Menghitung ringkasan dari Elasticsearch..."):
                summary = es_summary_for_filters(wilayah_curr if wilayah_curr else None)
            st.json(summary)
            prompt = build_llm_prompt_for_filters(summary)
            with st.spinner("Meminta insight ke LLM..."):
                answer = call_llm(prompt)
            st.markdown("### 🩺 Jawaban InsightNow")
            st.write(answer)

    else:
        wilayah_specific = st.selectbox("Pilih Wilayah", options=sorted(es_terms("Wilayah", size=200)))
        if st.button("Analisis Wilayah Terpilih"):
            with st.spinner("Menghitung ringkasan dari Elasticsearch..."):
                summary = es_summary_for_filters([wilayah_specific])
            st.json(summary)
            prompt = build_llm_prompt_for_filters(summary)
            with st.spinner("Meminta insight ke LLM..."):
                answer = call_llm(prompt)
            st.markdown("### 🩺 Jawaban InsightNow")
            st.write(answer)
