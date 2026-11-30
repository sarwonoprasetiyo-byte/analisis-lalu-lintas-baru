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
DIRECTION = "Arah kendaraan"
DIRECTIONS = ["Utara", "Selatan", "Timur", "Barat"]
VEHICLES = ["Sepeda Motor", "Kendaraan Ringan", "Kendaraan Berat"]
TOTAL = "Total (kend)"
FLOW = "Arus (kend/jam)"

DEFAULT = pd.DataFrame({
    LABEL: ["Interval 1", "Interval 1"],
    DIRECTION: ["Utara", "Selatan"],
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
            "arah": DIRECTION, "arah kendaraan": DIRECTION, "direction": DIRECTION,
            "durasi": DURATION, "durasi menit": DURATION,
            "sepeda_motor": VEHICLES[0], "sepeda motor": VEHICLES[0], "motor": VEHICLES[0],
            "kendaraan_ringan": VEHICLES[1], "kendaraan ringan": VEHICLES[1], "ringan": VEHICLES[1],
            "kendaraan_berat": VEHICLES[2], "kendaraan berat": VEHICLES[2], "berat": VEHICLES[2],
        }
        df = df.rename(columns={c: aliases.get(c.strip().lower(), c) for c in df.columns})
        required = [LABEL, DIRECTION, DURATION, *VEHICLES]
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
    df = raw[[LABEL, DIRECTION, DURATION, *VEHICLES]].copy().reset_index(drop=True)
    df[LABEL] = df[LABEL].fillna("").astype(str).str.strip()
    df[DIRECTION] = df[DIRECTION].fillna("").astype(str).str.strip().str.title()
    if (df[LABEL] == "").any():
        raise ValueError("Nama interval wajib diisi.")
    if (df[DIRECTION] == "").any():
        raise ValueError("Arah kendaraan wajib diisi.")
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
        st.divider()
        st.subheader("📂 Masukkan data CSV")
        uploaded = st.file_uploader(
            "Pilih file CSV dari komputer",
            type=["csv"],
            help="CSV harus memiliki kolom: Interval pengamatan, Arah kendaraan, Durasi (menit), Sepeda Motor, Kendaraan Ringan, Kendaraan Berat."
        )
        st.caption("CSV dengan pemisah koma atau titik koma didukung.")

    raw = None
    if uploaded is not None:
        try:
            raw = read_csv_upload(uploaded)
            st.success(f"File {uploaded.name} berhasil dibaca ({len(raw)} baris).")
        except ValueError as exc:
            st.error(str(exc))
            st.stop()
    else:
        st.info("Unggah CSV di panel kiri, atau masukkan data secara manual di tabel berikut.")
        raw = st.data_editor(
            DEFAULT.copy(), num_rows="dynamic", hide_index=True,
            use_container_width=True,
            column_config={
                LABEL: st.column_config.TextColumn("Interval / waktu", required=True),
                DIRECTION: st.column_config.SelectboxColumn("Arah kendaraan", options=DIRECTIONS, required=True),
                DURATION: st.column_config.NumberColumn("Durasi (menit)", min_value=0.01, step=1, required=True),
                **{v: st.column_config.NumberColumn(v, min_value=0, step=1, required=True) for v in VEHICLES}
            }
        )

    try:
        df, comp, result = analyze(raw)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()

    st.caption(f"{location or 'Lokasi belum diisi'} · {survey_date.strftime('%d/%m/%Y')} · {surveyor or 'Surveyor belum diisi'}")
    a, b, c, d = st.columns(4)
    a.metric("Total kendaraan", f"{result['total']:,}")
    b.metric("Durasi pengamatan", f"{result['minutes']:,.2f} menit")
    c.metric("Arus rata-rata", f"{result['avg']:,.2f} kend/jam")
    d.metric("Arus interval tertinggi", f"{result['peak']:,.2f} kend/jam")
    st.caption("Arus per jam dinormalisasi dari jumlah kendaraan dan durasi setiap interval.")
    st.subheader("Rekapitulasi berdasarkan arah")
    by_direction = df.groupby(DIRECTION).agg({**{v: "sum" for v in VEHICLES}, TOTAL: "sum"})
    by_direction[FLOW] = df.groupby(DIRECTION)[FLOW].sum()
    st.dataframe(by_direction, use_container_width=True)
    st.metric("Arah dengan volume terbesar", str(by_direction[TOTAL].idxmax()) if len(by_direction) else "—")

    tab1, tab2, tab3 = st.tabs(["Dashboard", "Tabel hasil", "Unduh CSV"])
    with tab1:
        left, right = st.columns(2)
        with left:
            fig = px.bar(comp, x="Jenis Kendaraan", y="Jumlah (kend)", color="Jenis Kendaraan",
                         title="Jumlah kendaraan berdasarkan jenis")
            st.plotly_chart(fig, use_container_width=True)
        with right:
            if result["total"]:
                fig = px.pie(comp, names="Jenis Kendaraan", values="Jumlah (kend)",
                             title="Komposisi kendaraan", hole=0.55)
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Belum ada kendaraan tercatat.")
        fig = px.line(df, x=LABEL, y=FLOW, color=DIRECTION, markers=True, title="Arus lalu lintas per interval dan arah")
        st.plotly_chart(fig, use_container_width=True)
        if result["total"]:
            st.success(
                f"Arus interval tertinggi: {', '.join(result['peaks'])} "
                f"({result['peak']:,.2f} kendaraan/jam)."
            )
    with tab2:
        st.subheader("Data per interval")
        st.dataframe(df, hide_index=True, use_container_width=True)
        st.subheader("Komposisi kendaraan")
        st.dataframe(comp, hide_index=True, use_container_width=True)
    with tab3:
        detail = df.copy()
        detail.insert(0, "Lokasi", location)
        detail.insert(1, "Tanggal", survey_date.isoformat())
        detail.insert(2, "Surveyor", surveyor)
        st.download_button("Unduh hasil perhitungan CSV", csv_bytes(detail),
                           "hasil_volume_lalu_lintas.csv", "text/csv")
        st.download_button("Unduh template CSV", csv_bytes(DEFAULT),
                           "template_data_lalu_lintas.csv", "text/csv")

if __name__ == "__main__":
    main()
