"""Traffic Analysis Dashboard | PJBL Teknik Sipil
Jalankan: streamlit run app.py
"""
from datetime import date
from io import BytesIO, StringIO

import pandas as pd
import plotly.express as px
import streamlit as st

LABEL = "Interval pengamatan"
DURATION = "Durasi (menit)"
VEHICLES = ["Sepeda Motor", "Kendaraan Ringan", "Kendaraan Berat"]
TOTAL = "Total (kend)"
FLOW = "Arus (kend/jam)"

DEFAULT = pd.DataFrame({
    LABEL: ["Interval 1"],
    DURATION: [60],
    VEHICLES[0]: [204],
    VEHICLES[1]: [82],
    VEHICLES[2]: [41],
})

def read_csv_upload(uploaded_file):
    """Membaca CSV umum, termasuk CSV Excel Indonesia (delimiter ;)."""
    try:
        raw_bytes = uploaded_file.getvalue()
        # Coba deteksi delimiter otomatis (koma atau titik koma)
        df = pd.read_csv(BytesIO(raw_bytes), sep=None, engine="python", encoding="utf-8-sig")
        df.columns = df.columns.astype(str).str.strip()
        # Pemetaan nama kolom alternatif
        aliases = {
            "interval": LABEL, "waktu": LABEL, "interval / waktu": LABEL,
            "durasi": DURATION, "durasi menit": DURATION,
            "sepeda_motor": VEHICLES[0], "sepeda motor": VEHICLES[0], "motor": VEHICLES[0],
            "kendaraan_ringan": VEHICLES[1], "kendaraan ringan": VEHICLES[1], "ringan": VEHICLES[1],
            "kendaraan_berat": VEHICLES[2], "kendaraan berat": VEHICLES[2], "berat": VEHICLES[2],
        }
        df = df.rename(columns={c: aliases.get(c.strip().lower(), c) for c in df.columns})
        required = [LABEL, DURATION, *VEHICLES]
        missing = [c for c in required if c not in df.columns]
        if missing:
            raise ValueError(
                "Kolom CSV belum lengkap. Wajib ada: " + ", ".join(required) +
                ". Kolom yang belum ditemukan: " + ", ".join(missing)
            )
        return df[required].copy()
    except Exception as exc:
        raise ValueError(f"Gagal membaca CSV: {exc}") from exc

def analyze(raw):
    if raw.empty:
        raise ValueError("Tambahkan minimal satu interval pengamatan.")
    df = raw[[LABEL, DURATION, *VEHICLES]].copy().reset_index(drop=True)
    df[LABEL] = df[LABEL].fillna("").astype(str).str.strip()
    if (df[LABEL] == "").any() or df[LABEL].duplicated().any():
        raise ValueError("Nama interval wajib diisi dan tidak boleh sama.")
    for col in [DURATION, *VEHICLES]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if df[col].isna().any() or not df[col].map(lambda x: pd.notna(x) and abs(x) != float("inf")).all():
            raise ValueError(f"Isi angka yang valid pada kolom {col}.")
    if (df[DURATION] <= 0).any():
        raise ValueError("Durasi pengamatan harus lebih besar dari nol.")
    for col in VEHICLES:
        if (df[col] < 0).any() or (df[col] % 1 != 0).any():
            raise ValueError(f"{col} harus berupa bilangan bulat nonnegatif.")
        df[col] = df[col].astype("int64")
    df[TOTAL] = df[VEHICLES].sum(axis=1)
    df[FLOW] = df[TOTAL] * 60 / df[DURATION]
    counts = df[VEHICLES].sum()
    total = int(counts.sum())
    minutes = float(df[DURATION].sum())
    comp = pd.DataFrame({
        "Jenis Kendaraan": VEHICLES,
        "Jumlah (kend)": counts.values,
        "Persentase (%)": counts.values * 100 / total if total else [0., 0., 0.]
    })
    peak = float(df[FLOW].max())
    peaks = df.loc[(df[FLOW] - peak).abs() < 1e-9, LABEL].tolist()
    return df, comp, {"total": total, "minutes": minutes,
                       "avg": total * 60 / minutes, "peak": peak, "peaks": peaks}

def csv_bytes(df):
    return df.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")

def main():
    st.set_page_config(page_title="Traffic Analysis | PJBL", page_icon="🚦", layout="wide")
    st.title("🚦 Traffic Analysis Dashboard")
    st.write("Analisis volume lalu lintas berdasarkan interval dan jenis kendaraan.")

    with st.sidebar:
        st.header("Pengaturan survei")
        location = st.text_input("Lokasi / ruas jalan")
        survey_date = st.date_input("Tanggal survei", value=date.today())
        surveyor = st.text_input("Nama surveyor / kelompok")
