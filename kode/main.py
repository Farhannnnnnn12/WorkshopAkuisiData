from pathlib import Path
import json
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib.patches import FancyBboxPatch, Polygon
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.ndimage import median_filter
from scipy.signal import butter, savgol_filter, sosfiltfilt


FOLDER = Path(__file__).resolve().parents[1]
WAJIB = [
    "id", "device_id", "boot_id", "seq", "uptime_ms", "measured_at",
    "ec", "ec_adc", "ec_mv", "calibration_version",
]


def _kotak_blok(ax, x, y, w, h, judul, isi, putus=False):
    """Gambar satu blok diagram alur bergaya akademik monokrom."""
    gaya_garis = (0, (4, 3)) if putus else "-"
    badan = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.06",
        facecolor="#F7F7F7" if putus else "white",
        edgecolor="#111111", linewidth=1.1, linestyle=gaya_garis,
    )
    ax.add_patch(badan)
    tinggi_kepala = 0.34
    kepala = FancyBboxPatch(
        (x, y + h - tinggi_kepala), w, tinggi_kepala,
        boxstyle="round,pad=0.02,rounding_size=0.06",
        facecolor="#E2E2E2", edgecolor="#111111",
        linewidth=1.0, linestyle=gaya_garis,
    )
    ax.add_patch(kepala)
    ax.text(
        x + w / 2, y + h - tinggi_kepala / 2, judul,
        ha="center", va="center", fontsize=7.3, fontweight="bold",
        color="#000000", fontfamily="serif",
    )
    ax.text(
        x + w / 2, y + (h - tinggi_kepala) / 2, isi,
        ha="center", va="center", fontsize=7.3, linespacing=1.35,
        color="#000000", fontfamily="serif",
    )


def _panah(ax, x1, y1, x2, y2, putus=False):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops={
            "arrowstyle": "-|>", "color": "#111111",
            "lw": 1.25, "mutation_scale": 11,
            "linestyle": "--" if putus else "-",
        },
    )


def buat_diagram_pipeline(
    n_total=5000, n_sesi=6, waktu_diisi=95, n_jenuh=0,
    sesi_uji=None, sesi_dikecualikan=None, n_uji=5000,
    n_dikecualikan=0, skala_ec=10.0, batas_jenuh_sesi=10.0,
):
    """Simpan blok diagram alur pengolahan dan pemilihan filter sinyal EC."""
    sesi_uji = sesi_uji or list(range(1, n_sesi + 1))
    sesi_dikecualikan = sesi_dikecualikan or []
    label_uji = f"Sesi {sesi_uji[0]}-{sesi_uji[-1]}" if len(sesi_uji) > 1 else f"Sesi {sesi_uji[0]}"
    skala_txt = f"{skala_ec:.3f}".replace(".", ",")
    n_total_txt = f"{n_total:,}".replace(",", ".")
    n_uji_txt = f"{n_uji:,}".replace(",", ".")

    fig, ax = plt.subplots(figsize=(11.4, 4.55))
    ax.set_xlim(0, 11.4)
    ax.set_ylim(0, 4.55)
    ax.axis("off")

    ax.text(
        5.7, 4.35, "Blok Diagram Alur Pengolahan dan Pemilihan Filter Sinyal EC",
        ha="center", va="center", fontsize=11.5, fontweight="bold",
        color="#000000", fontfamily="serif",
    )

    # Baris atas: Tahap 1 Akuisisi & Tahap 2 Validasi/Kejenuhan
    y1, h1 = 2.78, 1.28
    ym1 = y1 + h1 / 2
    _kotak_blok(ax, 0.16, y1, 1.54, h1, "Data Mentah", f"Data sensor baru.csv\n{n_total_txt} baris, 18 kolom\ndata-ec-v1")
    _panah(ax, 1.72, ym1, 1.94, ym1)
    _kotak_blok(ax, 1.96, y1, 1.62, h1, "1. Pemisahan Sesi", f"Deteksi ubah boot_id\n{n_sesi} sesi terpisah\n5 jeda 1,3-35,7 mnt")
    _panah(ax, 3.60, ym1, 3.82, ym1)
    _kotak_blok(ax, 3.84, y1, 1.70, h1, "2. Waktu & Drift", f"Interpolasi uptime_ms\nEkstrapolasi 30 tepi\n{waktu_diisi} waktu diisi")
    _panah(ax, 5.56, ym1, 5.78, ym1)
    _kotak_blok(ax, 5.80, y1, 1.58, h1, "3. Validasi & Jenuh", f"ec_adc = 4095\n(batas ADC 12-bit)\n{n_jenuh} titik jenuh")
    _panah(ax, 7.40, ym1, 7.62, ym1)

    # Diamond keputusan
    cx, cy, hw, hh = 8.30, ym1, 0.66, 0.56
    belah_ketupat = Polygon(
        [(cx - hw, cy), (cx, cy + hh), (cx + hw, cy), (cx, cy - hh)],
        closed=True, facecolor="#EFEFEF", edgecolor="#111111", linewidth=1.15,
    )
    ax.add_patch(belah_ketupat)
    ax.text(
        cx, cy, f"Jenuh Sesi\n> {batas_jenuh_sesi:g}%?",
        ha="center", va="center", fontsize=7.5, fontweight="bold",
        color="#000000", fontfamily="serif",
    )

    # Cabang kanan: Sesi dikecualikan (jika ada)
    _panah(ax, cx + hw, cy, 9.54, cy, putus=True)
    if sesi_dikecualikan:
        s_excl = ", ".join(str(s) for s in sesi_dikecualikan)
        n_excl_txt = f"{n_dikecualikan:,}".replace(",", ".")
        ax.text(9.25, cy + 0.16, "Ya", ha="center", va="bottom", fontsize=7.2, color="#000000", fontfamily="serif")
        _kotak_blok(ax, 9.56, y1, 1.68, h1, f"Sesi {s_excl} Dikecualikan", f"{n_excl_txt} baris\nMasuk audit & grafik\nTidak ikut uji filter", putus=True)
        _panah(ax, 10.40, y1, 10.40, 1.84, putus=True)
        ax.text(10.46, 2.32, f"Audit Sesi {s_excl}", ha="left", va="center", fontsize=7.1, color="#000000", fontfamily="serif")
    else:
        ax.text(9.25, cy + 0.16, "Ya\n(0 sesi)", ha="center", va="bottom", fontsize=7.2, color="#000000", fontfamily="serif")
        _kotak_blok(ax, 9.56, y1, 1.68, h1, "Sesi Dikecualikan", "Tidak ada sesi\n0 baris dikecualikan\nSemua sesi layak uji", putus=True)

    # Cabang bawah: Sesi layak uji lanjut ke baris bawah
    y_jalur = 2.32
    ax.plot([cx, cx, 1.06], [cy - hh, y_jalur, y_jalur], color="#111111", lw=1.25)
    _panah(ax, 1.06, y_jalur, 1.06, 1.84)
    ax.text(4.80, y_jalur + 0.12, f"Tidak: {label_uji}, n = {n_uji_txt} sampel layak uji", ha="center", va="bottom", fontsize=7.5, color="#000000", fontfamily="serif")

    # Baris bawah: Tahap 3 Pemrosesan, Tahap 4 Analisis, Tahap 5 Keluaran
    y2, h2 = 0.22, 1.60
    ym2 = y2 + h2 / 2
    _kotak_blok(ax, 0.16, y2, 1.80, h2, "4. Filter Hampel", f"Jendela 21 per sesi\nAmbang 3x1,4826xMAD\nOutlier -> ec_bersih\nS = {skala_txt} satuan")
    _panah(ax, 1.98, ym2, 2.20, ym2)
    _kotak_blok(ax, 2.22, y2, 1.78, h2, "5. Skenario Noise", "seed = 42, berbasis S\nN1: Gaussian 0,5S\nN2: Spike +/-2,5S 5%\nN3: Gabungan N1 + N2")
    _panah(ax, 4.02, ym2, 4.24, ym2)

    # Blok kelompok 4 filter paralel
    fx, fw = 4.26, 2.54
    kotak_f = FancyBboxPatch(
        (fx, y2), fw, h2,
        boxstyle="round,pad=0.02,rounding_size=0.06",
        facecolor="white", edgecolor="#111111", linewidth=1.1,
    )
    ax.add_patch(kotak_f)
    kepala_f = FancyBboxPatch(
        (fx, y2 + h2 - 0.34), fw, 0.34,
        boxstyle="round,pad=0.02,rounding_size=0.06",
        facecolor="#E2E2E2", edgecolor="#111111", linewidth=1.0,
    )
    ax.add_patch(kepala_f)
    ax.text(fx + fw / 2, y2 + h2 - 0.17, "6. Uji 4 Filter per Sesi", ha="center", va="center", fontsize=8.0, fontweight="bold", color="#000000", fontfamily="serif")
    daftar_filter = [
        "Moving Average: jendela 5..61",
        "Median: jendela 3..51",
        "Butterworth Orde 4: 0,005..0,2 Hz",
        "Savitzky-Golay Orde 3: 11..101",
    ]
    for idx, label_f in enumerate(daftar_filter):
        fy = y2 + h2 - 0.62 - idx * 0.285
        sub = FancyBboxPatch(
            (fx + 0.10, fy), fw - 0.20, 0.22,
            boxstyle="round,pad=0.01,rounding_size=0.03",
            facecolor="#F5F5F5", edgecolor="#555555", linewidth=0.75,
        )
        ax.add_patch(sub)
        ax.text(fx + fw / 2, fy + 0.11, label_f, ha="center", va="center", fontsize=7.1, color="#000000", fontfamily="serif")

    _panah(ax, 6.82, ym2, 7.04, ym2)
    _kotak_blok(ax, 7.06, y2, 1.98, h2, "7. Analisis FFT & RMSE", "Spektrum FFT tiap sesi\nRMSE gabungan & sesi\nPilih RMSE terendah\nTarget turun >= 25%")
    _panah(ax, 9.06, ym2, 9.28, ym2)
    _kotak_blok(ax, 9.30, y2, 1.94, h2, "8. Keluaran", "13 CSV data_olahan/\n15 PNG hasil/\nParameter config.json\nLaporan & evaluasi")

    plt.savefig(HASIL / "00_diagram_pipeline.png", dpi=220, bbox_inches="tight", facecolor="white")
    plt.close()


def simpan_grafik(nama):
    if plt.gcf().get_layout_engine() is None:
        plt.tight_layout()
    plt.savefig(HASIL / nama, dpi=150)
    plt.close()


def plot_per_sesi(ax, df, nilai, label, **kwargs):
    """Plot berbasis waktu tanpa menarik garis melewati jeda antarsesi."""
    nilai = np.asarray(nilai)
    warna = kwargs.pop("color", None)
    for urutan, (_, g) in enumerate(df.groupby("sesi", sort=False)):
        posisi = df.index.get_indexer(g.index)
        (garis,) = ax.plot(
            g["waktu_rekonstruksi"], nilai[posisi],
            label=label if urutan == 0 else "_nolegend_", color=warna, **kwargs,
        )
        warna = garis.get_color()


def rmse(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    return float(np.sqrt(np.mean((a - b) ** 2)))


def mad_lokal(a):
    valid = a[np.isfinite(a)]
    if not len(valid):
        return np.nan
    median = np.median(valid)
    return np.median(np.abs(valid - median))


def panjang_run_kosong(mask):
    """Panjang kelompok nilai kosong pada setiap posisi."""
    grup = mask.ne(mask.shift()).cumsum()
    return mask.groupby(grup).transform("sum").where(mask, 0)


def rekonstruksi_waktu(uptime, waktu_ms, n_tepi=30):
    """Isi waktu kosong dari uptime.

    Celah di tengah: interpolasi linear antara dua timestamp valid terdekat.
    Celah di awal/akhir sesi: ekstrapolasi garis lurus dari n_tepi sampel valid
    terdekat, sehingga pergeseran (drift) jam terhadap uptime ikut terhitung.
    """
    uptime = np.asarray(uptime, dtype=float)
    waktu_ms = np.asarray(waktu_ms, dtype=float)
    valid = np.isfinite(waktu_ms) & np.isfinite(uptime)
    hasil = waktu_ms.copy()
    if valid.sum() == 1:
        offset = waktu_ms[valid][0] - uptime[valid][0]
        kosong = ~valid & np.isfinite(uptime)
        hasil[kosong] = uptime[kosong] + offset
        return hasil
    u_valid, w_valid = uptime[valid], waktu_ms[valid]
    urut = np.argsort(u_valid)
    u_valid, w_valid = u_valid[urut], w_valid[urut]
    kosong = ~valid & np.isfinite(uptime)
    tengah = kosong & (uptime >= u_valid[0]) & (uptime <= u_valid[-1])
    hasil[tengah] = np.interp(uptime[tengah], u_valid, w_valid)
    for sisi, mask in (("awal", kosong & (uptime < u_valid[0])), ("akhir", kosong & (uptime > u_valid[-1]))):
        if mask.any():
            u_fit = u_valid[:n_tepi] if sisi == "awal" else u_valid[-n_tepi:]
            w_fit = w_valid[:n_tepi] if sisi == "awal" else w_valid[-n_tepi:]
            b, a = np.polyfit(u_fit, w_fit, 1)
            hasil[mask] = a + b * uptime[mask]
    return hasil


def filter_sesi(x, metode, nilai, dt):
    if metode == "Butterworth":
        fs = 1 / dt
        if not 0 < nilai < fs / 2:
            raise ValueError(f"cutoff {nilai} Hz harus di bawah Nyquist {fs / 2:.4f} Hz")
        return sosfiltfilt(butter(4, nilai, fs=fs, output="sos"), x)
    if metode not in {"Moving average", "Median", "Savitzky-Golay"}:
        raise ValueError(f"metode filter tidak dikenal: {metode}")
    if nilai % 2 != 1 or nilai < 3 or nilai > len(x):
        raise ValueError(f"jendela {nilai} tidak sesuai panjang sesi {len(x)}")
    if metode == "Moving average":
        return pd.Series(x).rolling(nilai, center=True, min_periods=1).mean().to_numpy()
    if metode == "Median":
        return median_filter(x, size=nilai, mode="nearest")
    if nilai <= 3:
        raise ValueError("jendela Savitzky-Golay harus lebih besar dari orde polinom 3")
    return savgol_filter(x, nilai, 3)


def jalankan():
    global HASIL
    with open(FOLDER / "config.json", encoding="utf-8") as f:
        cfg = json.load(f)

    file_input = FOLDER / cfg["file_input"]
    if not file_input.is_file():
        raise ValueError(f"File CSV tidak ditemukan: {file_input}")
    try:
        df = pd.read_csv(file_input)
    except pd.errors.EmptyDataError as exc:
        raise ValueError("File CSV kosong.") from exc
    if df.empty:
        raise ValueError("File CSV tidak memiliki baris data.")
    kurang = sorted(set(WAJIB) - set(df.columns))
    if kurang:
        raise ValueError("Kolom wajib tidak ditemukan: " + ", ".join(kurang))

    DATA_OLAHAN = FOLDER / cfg.get("folder_data_olahan", "data_olahan")
    DATA_OLAHAN.mkdir(parents=True, exist_ok=True)
    HASIL = FOLDER / cfg["folder_hasil"]
    HASIL.mkdir(parents=True, exist_ok=True)
    print(f"Sumber data: {file_input.name}")
    versi = df["calibration_version"].dropna().astype(str).unique()
    print("Label versi data EC:", ", ".join(versi))

    for kolom in ["seq", "uptime_ms", "ec", "ec_adc", "ec_mv"]:
        df[kolom] = pd.to_numeric(df[kolom], errors="coerce")
    df["waktu_asli"] = pd.to_datetime(df["measured_at"], utc=True, errors="coerce")
    df["sesi"] = df["boot_id"].ne(df["boot_id"].shift()).cumsum()
    df["waktu_rekonstruksi"] = df["waktu_asli"].copy()
    df["waktu_diisi"] = False

    sesi_info = []
    for sesi, g in df.groupby("sesi", sort=False):
        valid_waktu = g.dropna(subset=["waktu_asli", "uptime_ms"])
        if valid_waktu.empty:
            sesi_info.append({
                "sesi": int(sesi), "boot_id": str(g["boot_id"].iloc[0]),
                "jumlah": len(g), "catatan": "Tidak ada acuan waktu",
            })
            continue
        waktu_ms = valid_waktu["waktu_asli"].dt.as_unit("ms").astype("int64")
        selisih = (waktu_ms - valid_waktu["uptime_ms"]) / 1000
        # Diagnostik: seberapa besar error jika memakai satu offset median saja.
        error_median = selisih - selisih.median()
        waktu_semua = pd.Series(np.nan, index=g.index)
        waktu_semua[valid_waktu.index] = waktu_ms.astype(float)
        prediksi_ms = np.round(rekonstruksi_waktu(g["uptime_ms"], waktu_semua))
        prediksi = pd.Series(
            pd.to_datetime(prediksi_ms, unit="ms", utc=True), index=g.index
        ).astype(df["waktu_rekonstruksi"].dtype)
        kosong = g["waktu_asli"].isna() & prediksi.notna()
        df.loc[g.index[kosong], "waktu_rekonstruksi"] = prediksi[kosong]
        df.loc[g.index[kosong], "waktu_diisi"] = True
        delta = g["uptime_ms"].diff() / 1000
        delta_jam = valid_waktu["waktu_asli"].diff().dt.total_seconds()
        sesi_info.append({
            "sesi": int(sesi),
            "boot_id": str(g["boot_id"].iloc[0]),
            "jumlah": len(g),
            "awal_utc": str(df.loc[g.index, "waktu_rekonstruksi"].min()),
            "akhir_utc": str(df.loc[g.index, "waktu_rekonstruksi"].max()),
            "interval_median_s": float(delta[delta > 0].median()),
            "interval_jam_rata2_s": float(
                (valid_waktu["waktu_asli"].iloc[-1] - valid_waktu["waktu_asli"].iloc[0]).total_seconds()
                / max(len(valid_waktu) - 1, 1)
            ) if len(valid_waktu) > 1 else np.nan,
            "drift_jam_vs_uptime_s": float(selisih.iloc[-1] - selisih.iloc[0]),
            "rmse_jika_offset_median_s": rmse(error_median, np.zeros(len(error_median))),
            "seq_tidak_berurutan": int((g["seq"].diff().dropna() != 1).sum()),
            "waktu_diisi": int(kosong.sum()),
        })


    # Jenuh: hanya dari ec_adc = 4095 (batas ADC 12-bit), tanpa syarat ec_mv.
    df["ec_adc_jenuh"] = df["ec_adc"].eq(4095)
    df["ec_valid"] = (
        np.isfinite(df["ec"]) & np.isfinite(df["ec_adc"])
        & df["ec_adc"].between(0, 4094) & ~df["ec_adc_jenuh"]
    )
    df["ec_outlier"] = False
    df["ec_diisi"] = False
    df["ec_bersih"] = np.nan

    window = int(cfg["hampel_window"])
    if window < 3 or window % 2 == 0:
        raise ValueError("hampel_window harus bilangan ganjil minimal 3.")
    max_gap = int(cfg["max_interpolation_gap"])
    if max_gap < 0:
        raise ValueError("max_interpolation_gap tidak boleh negatif.")

    for _, g in df.groupby("sesi", sort=False):
        x = g["ec"].where(g["ec_valid"])
        median = x.rolling(window, center=True, min_periods=1).median()
        mad = x.rolling(window, center=True, min_periods=1).apply(mad_lokal, raw=True)
        beda = (x - median).abs()
        outlier = (beda > cfg["hampel_sigma"] * 1.4826 * mad) & (mad > 0)
        bersih = x.mask(outlier, median)

        kosong_awal = bersih.isna()
        panjang_gap = panjang_run_kosong(kosong_awal)
        interpolasi = bersih.interpolate(limit_direction="both", limit_area="inside")
        boleh_diisi = kosong_awal & (panjang_gap <= max_gap)
        bersih = bersih.where(~boleh_diisi, interpolasi)

        df.loc[g.index, "ec_outlier"] = outlier.fillna(False)
        df.loc[g.index, "ec_diisi"] = boleh_diisi & bersih.notna()
        df.loc[g.index, "ec_bersih"] = bersih

    validitas_sesi = (
        df.groupby("sesi", sort=False)
        .agg(
            boot_id=("boot_id", "first"),
            jumlah_total=("id", "size"),
            jumlah_valid=("ec_valid", "sum"),
            adc_jenuh=("ec_adc_jenuh", "sum"),
            outlier_ec=("ec_outlier", "sum"),
            nilai_diisi=("ec_diisi", "sum"),
        )
        .reset_index()
    )
    validitas_sesi["persen_valid"] = 100 * validitas_sesi["jumlah_valid"] / validitas_sesi["jumlah_total"]
    validitas_sesi["persen_jenuh"] = 100 * validitas_sesi["adc_jenuh"] / validitas_sesi["jumlah_total"]
    batas_jenuh_sesi = float(cfg.get("max_jenuh_persen_sesi", 10.0))
    validitas_sesi["dipakai_uji_filter"] = validitas_sesi["persen_jenuh"] <= batas_jenuh_sesi
    sesi_uji = validitas_sesi.loc[validitas_sesi["dipakai_uji_filter"], "sesi"].tolist()
    sesi_dikecualikan = validitas_sesi.loc[~validitas_sesi["dipakai_uji_filter"], "sesi"].tolist()
    if not sesi_uji:
        raise ValueError("Tidak ada sesi yang lolos batas jenuh untuk uji filter.")

    audit_ec = pd.DataFrame([{
        "sensor": "EC",
        "jumlah_total": len(df),
        "jumlah_valid": int(df["ec_valid"].sum()),
        "persen_valid": 100 * df["ec_valid"].mean(),
        "nilai_kosong_atau_nonfinite": int((~np.isfinite(df["ec"])).sum()),
        "sinyal_jenuh": int(df["ec_adc_jenuh"].sum()),
        "adc_lain_di_luar_rentang": int((df["ec_adc"].notna() & ~df["ec_adc"].between(0, 4095)).sum()),
        "outlier_hampel": int(df["ec_outlier"].sum()),
        "nilai_diinterpolasi": int(df["ec_diisi"].sum()),
    }])
    log = [
        {"langkah": "Waktu kosong/tidak terbaca", "jumlah": int(df["waktu_asli"].isna().sum()), "alasan": "Tanggal tidak tersedia atau tidak dapat dibaca"},
        {"langkah": "Waktu direkonstruksi", "jumlah": int(df["waktu_diisi"].sum()), "alasan": "Interpolasi linear terhadap uptime; tepi sesi diekstrapolasi dari 30 sampel valid terdekat"},
        {"langkah": "EC kosong/nonfinite", "jumlah": int((~np.isfinite(df["ec"])).sum()), "alasan": "Nilai EC kosong atau bukan angka terhingga"},
        {"langkah": "Sinyal EC jenuh", "jumlah": int(df["ec_adc_jenuh"].sum()), "alasan": "ec_adc = 4095 (mentok di batas ADC 12-bit)"},
        {"langkah": "EC tidak valid lainnya", "jumlah": int((~df["ec_valid"] & ~df["ec_adc_jenuh"] & np.isfinite(df["ec"])).sum()), "alasan": "ec_adc kosong atau di luar 0-4094"},
        {"langkah": "Outlier EC", "jumlah": int(df["ec_outlier"].sum()), "alasan": "Hampel per sesi; diganti median hanya pada ec_bersih"},
        {"langkah": "EC diinterpolasi", "jumlah": int(df["ec_diisi"].sum()), "alasan": f"Hanya celah internal hingga {max_gap} sampel"},
        {"langkah": "Sesi dikecualikan dari uji filter", "jumlah": int(df["sesi"].isin(sesi_dikecualikan).sum()), "alasan": f"Sesi {sesi_dikecualikan}: persentase jenuh > {batas_jenuh_sesi:g}%"},
    ]

    df_uji = df[df["sesi"].isin(sesi_uji)].copy()
    if df_uji["ec_bersih"].isna().any():
        jumlah = int(df_uji["ec_bersih"].isna().sum())
        raise ValueError(f"Ada {jumlah} nilai ec_bersih kosong pada sesi uji; evaluasi segmen sebelum menjalankan filter.")

    kelompok_semua = [g for _, g in df.groupby("sesi", sort=False)]
    interval_semua = [np.median(np.diff(g["uptime_ms"].to_numpy(dtype=float)) / 1000) for g in kelompok_semua]
    kelompok = [g for _, g in df_uji.groupby("sesi", sort=False)]
    nomor_sesi_uji = [int(g["sesi"].iloc[0]) for g in kelompok]
    acuan = [g["ec_bersih"].to_numpy(dtype=float) for g in kelompok]
    interval = [np.median(np.diff(g["uptime_ms"].to_numpy(dtype=float)) / 1000) for g in kelompok]
    if any(not np.isfinite(dt) or dt <= 0 for dt in interval_semua):
        raise ValueError("Interval uptime per sesi tidak valid.")

    target = np.concatenate(acuan)
    skala_ec = float(np.std(target, ddof=1))
    if not np.isfinite(skala_ec) or skala_ec <= 0:
        raise ValueError("Simpangan baku EC nol atau tidak terdefinisi; uji noise relatif dihentikan.")
    gaussian_std = float(cfg["noise_gaussian_std_factor"]) * skala_ec
    spike_besar = float(cfg["spike_factor"]) * skala_ec

    rng = np.random.default_rng(cfg["seed"])
    skenario = {}
    for nama in ["N1", "N2", "N3"]:
        hasil_noise = []
        for x in acuan:
            noise = np.zeros(len(x))
            if nama in ("N1", "N3"):
                noise += rng.normal(0, gaussian_std, len(x))
            if nama in ("N2", "N3"):
                jumlah_spike = round(len(x) * cfg["spike_persen"] / 100)
                indeks = rng.choice(len(x), size=jumlah_spike, replace=False)
                noise[indeks] += rng.choice([-1, 1], size=jumlah_spike) * spike_besar
            hasil_noise.append(x + noise)
        skenario[nama] = hasil_noise

    parameter = [("Moving average", int(v)) for v in cfg["moving_average_windows"]]
    parameter += [("Median", int(v)) for v in cfg["median_windows"]]
    parameter += [("Butterworth", float(v)) for v in cfg["butterworth_cutoffs_hz"]]
    parameter += [("Savitzky-Golay", int(v)) for v in cfg["savgol_windows"]]

    rows, rows_sesi, keluaran = [], [], {}
    for nama, data_noise in skenario.items():
        baseline = rmse(np.concatenate(data_noise), target)
        for metode, nilai in parameter:
            try:
                hasil_sesi = [filter_sesi(x, metode, nilai, dt) for x, dt in zip(data_noise, interval)]
            except ValueError as exc:
                raise ValueError(f"Filter {metode} parameter {nilai}: {exc}") from exc
            nilai_rmse = rmse(np.concatenate(hasil_sesi), target)
            rows.append({
                "skenario": nama, "filter": metode, "parameter": nilai,
                "rmse_awal": baseline, "rmse_filter": nilai_rmse,
                "penurunan_persen": 100 * (baseline - nilai_rmse) / baseline if baseline else 0,
            })
            for nomor_sesi, awal, hasil, acuan_sesi in zip(nomor_sesi_uji, data_noise, hasil_sesi, acuan):
                awal_rmse = rmse(awal, acuan_sesi)
                akhir_rmse = rmse(hasil, acuan_sesi)
                rows_sesi.append({
                    "skenario": nama, "sesi": nomor_sesi, "filter": metode, "parameter": nilai,
                    "rmse_awal": awal_rmse, "rmse_filter": akhir_rmse,
                    "penurunan_persen": 100 * (awal_rmse - akhir_rmse) / awal_rmse if awal_rmse else 0,
                })
            keluaran[(nama, metode, nilai)] = np.concatenate(hasil_sesi)

    hasil_filter = pd.DataFrame(rows)
    hasil_filter_sesi = pd.DataFrame(rows_sesi)
    terbaik = hasil_filter.loc[hasil_filter.groupby("skenario")["rmse_filter"].idxmin()].copy()
    terbaik["target_25_persen"] = terbaik["penurunan_persen"] >= 25
    terbaik_per_metode = hasil_filter.loc[
        hasil_filter.groupby(["skenario", "filter"])["rmse_filter"].idxmin()
    ].copy()

    hasil_sinyal = df_uji[["id", "sesi", "waktu_rekonstruksi", "ec", "ec_adc", "ec_mv", "ec_valid", "ec_outlier", "ec_diisi", "ec_bersih"]].copy()
    slug_filter = {
        "Moving average": "moving_average",
        "Median": "median",
        "Butterworth": "butterworth",
        "Savitzky-Golay": "savitzky_golay",
    }
    for nama in skenario:
        baris = terbaik[terbaik["skenario"] == nama].iloc[0]
        hasil_sinyal[nama + "_bernoise"] = np.concatenate(skenario[nama])
        hasil_sinyal[nama + "_filter_terbaik"] = keluaran[(nama, baris["filter"], baris["parameter"])]
        for _, pilihan in terbaik_per_metode[terbaik_per_metode["skenario"] == nama].iterrows():
            kolom = f"{nama}_{slug_filter[pilihan['filter']]}"
            hasil_sinyal[kolom] = keluaran[(nama, pilihan["filter"], pilihan["parameter"])]

    # Ringkas jeda nyata antarsesi dan ambil 10 sampel pada kedua sisi transisi.
    transisi_rows = []
    sampel_transisi = []
    for nomor in range(len(kelompok_semua) - 1):
        sebelum = kelompok_semua[nomor]
        sesudah = kelompok_semua[nomor + 1]
        akhir = sebelum.iloc[-1]
        awal = sesudah.iloc[0]
        waktu_akhir = df.loc[akhir.name, "waktu_rekonstruksi"]
        waktu_awal = df.loc[awal.name, "waktu_rekonstruksi"]
        jeda_s = (waktu_awal - waktu_akhir).total_seconds()
        interval_acuan = float(np.median([interval_semua[nomor], interval_semua[nomor + 1]]))
        if jeda_s <= 0:
            status = "waktu mundur/bertumpuk"
        elif jeda_s <= 1.5 * interval_acuan:
            status = "langsung berlanjut"
        else:
            status = "ada jeda/kosong"
        label = f"Sesi {nomor + 1} ke {nomor + 2}"
        transisi_rows.append({
            "transisi": label,
            "sesi_sebelum": nomor + 1,
            "sesi_sesudah": nomor + 2,
            "waktu_akhir_utc": waktu_akhir,
            "waktu_awal_utc": waktu_awal,
            "jeda_detik": jeda_s,
            "interval_acuan_detik": interval_acuan,
            "status": status,
        })
        for posisi, indeks in enumerate(sebelum.tail(10).index, -len(sebelum.tail(10))):
            sampel_transisi.append({
                "transisi": label, "posisi": posisi, "label_T": f"T{posisi}",
                "sesi": nomor + 1, "waktu_asli": df.at[indeks, "waktu_asli"],
                "waktu_rekonstruksi": df.at[indeks, "waktu_rekonstruksi"],
                "waktu_diisi": df.at[indeks, "waktu_diisi"],
                "ec_mentah": df.at[indeks, "ec"], "ec_bersih": df.at[indeks, "ec_bersih"],
            })
        for posisi, indeks in enumerate(sesudah.head(10).index, 1):
            sampel_transisi.append({
                "transisi": label, "posisi": posisi, "label_T": f"T+{posisi}",
                "sesi": nomor + 2, "waktu_asli": df.at[indeks, "waktu_asli"],
                "waktu_rekonstruksi": df.at[indeks, "waktu_rekonstruksi"],
                "waktu_diisi": df.at[indeks, "waktu_diisi"],
                "ec_mentah": df.at[indeks, "ec"], "ec_bersih": df.at[indeks, "ec_bersih"],
            })
    ringkasan_transisi = pd.DataFrame(transisi_rows)
    data_transisi = pd.DataFrame(sampel_transisi)

    ringkasan_ec = pd.DataFrame([{
        "jumlah_data": len(df),
        "jumlah_data_uji": len(df_uji),
        "jumlah_sesi": df["sesi"].nunique(),
        "sesi_uji": ", ".join(str(s) for s in sesi_uji),
        "sesi_dikecualikan": ", ".join(str(s) for s in sesi_dikecualikan),
        "ec_min_bersih": float(df_uji["ec_bersih"].min()),
        "ec_max_bersih": float(df_uji["ec_bersih"].max()),
        "simpangan_baku_s": skala_ec,
        "gaussian_std_0_5s": gaussian_std,
        "spike_2_5s": spike_besar,
        "seed": cfg["seed"],
        "calibration_version": ", ".join(versi),
    }])

    df.to_csv(DATA_OLAHAN / "data_hasil_audit.csv", index=False)
    audit_ec.to_csv(DATA_OLAHAN / "audit_ec.csv", index=False)
    validitas_sesi.to_csv(DATA_OLAHAN / "validitas_ec_per_sesi.csv", index=False)
    pd.DataFrame(log).to_csv(DATA_OLAHAN / "log_pembersihan_ec.csv", index=False)
    pd.DataFrame(sesi_info).to_csv(DATA_OLAHAN / "ringkasan_sesi.csv", index=False)
    ringkasan_ec.to_csv(DATA_OLAHAN / "ringkasan_ec.csv", index=False)
    hasil_filter.to_csv(DATA_OLAHAN / "hasil_perbandingan_filter_ec.csv", index=False)
    hasil_filter_sesi.to_csv(DATA_OLAHAN / "hasil_perbandingan_filter_ec_per_sesi.csv", index=False)
    terbaik.to_csv(DATA_OLAHAN / "filter_terbaik_ec.csv", index=False)
    terbaik_per_metode.to_csv(DATA_OLAHAN / "filter_terbaik_per_metode_ec.csv", index=False)
    hasil_sinyal.to_csv(DATA_OLAHAN / "sinyal_perbandingan_ec.csv", index=False)
    ringkasan_transisi.to_csv(DATA_OLAHAN / "ringkasan_transisi_sesi.csv", index=False)
    data_transisi.to_csv(DATA_OLAHAN / "data_transisi_10_sampel.csv", index=False)

    buat_diagram_pipeline(
        n_total=len(df),
        n_sesi=int(df["sesi"].nunique()),
        waktu_diisi=int(df["waktu_diisi"].sum()),
        n_jenuh=int(df["ec_adc_jenuh"].sum()),
        sesi_uji=sesi_uji,
        sesi_dikecualikan=sesi_dikecualikan,
        n_uji=len(df_uji),
        n_dikecualikan=int(df["sesi"].isin(sesi_dikecualikan).sum()),
        skala_ec=skala_ec,
        batas_jenuh_sesi=batas_jenuh_sesi,
    )

    fig, ax = plt.subplots(figsize=(11, 4))
    for sesi, g in df.groupby("sesi", sort=False):
        ax.plot(g["waktu_rekonstruksi"], np.full(len(g), sesi), ".", markersize=1, label=f"Sesi {sesi}")
    ax.set(title="Linimasa sesi (ruang kosong = alat mati/restart, tidak ada sampel)", xlabel="Waktu UTC", ylabel="Sesi")
    ax.grid(alpha=.3)
    simpan_grafik("01_timeline_sesi.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    warna_valid = ["tab:blue" if ok else "tab:orange" for ok in validitas_sesi["dipakai_uji_filter"]]
    batang = ax.bar(validitas_sesi["sesi"].astype(str), validitas_sesi["persen_valid"], color=warna_valid)
    label_bar = [
        f"{p:.1f}%" if ok else f"{p:.1f}%\n(dikecualikan)"
        for p, ok in zip(validitas_sesi["persen_valid"], validitas_sesi["dipakai_uji_filter"])
    ]
    ax.bar_label(batang, labels=label_bar, padding=3, fontsize=8.5)
    judul_valid = (
        "Validitas EC per sesi (oranye = jenuh > 10%, dikecualikan dari uji filter)"
        if sesi_dikecualikan else "Validitas EC per sesi (semua sesi lolos uji filter)"
    )
    ax.set(title=judul_valid, xlabel="Sesi", ylabel="Data EC valid (%)", ylim=(0, 115))
    ax.grid(axis="y", alpha=.3)
    simpan_grafik("02_validitas_ec_per_sesi.png")

    fig, ax = plt.subplots(figsize=(11, 4))
    plot_per_sesi(ax, df, df["ec"], "EC mentah", alpha=.5)
    plot_per_sesi(ax, df, df["ec_bersih"], "EC bersih", linewidth=1)
    jenuh = df[df["ec_adc_jenuh"]]
    if not jenuh.empty:
        ax.scatter(jenuh["waktu_rekonstruksi"], jenuh["ec"], s=3, color="red", zorder=3,
                   label=f"Jenuh ec_adc = 4095 ({len(jenuh)} titik)")
    for s_excl in sesi_dikecualikan:
        g_excl = df[df["sesi"] == s_excl]
        ax.axvspan(g_excl["waktu_rekonstruksi"].min(), g_excl["waktu_rekonstruksi"].max(),
                   color="orange", alpha=.09, label=f"Sesi {s_excl} (dikecualikan dari uji filter)")
    ax.set(title="Sinyal EC sebelum dan sesudah pembersihan (semua sesi)", xlabel="Waktu UTC", ylabel="EC (satuan data)")
    ax.legend(fontsize=8); ax.grid(alpha=.3)
    simpan_grafik("03_ec_bersih.png")

    fig, ax = plt.subplots(figsize=(9, 4))
    for nomor, x, dt in zip(nomor_sesi_uji, acuan, interval):
        frekuensi = np.fft.rfftfreq(len(x), dt)
        amplitudo = np.abs(np.fft.rfft(x - x.mean())) * 2 / len(x)
        ax.plot(frekuensi, amplitudo, label=f"Sesi {nomor}", alpha=.7)
    for cutoff in sorted(terbaik.loc[terbaik["filter"] == "Butterworth", "parameter"].unique()):
        ax.axvline(cutoff, linestyle="--", color="black", label=f"Cutoff terpilih {cutoff:g} Hz")
    label_sesi_uji = ", ".join(str(s) for s in sesi_uji)
    ax.set(title=f"Spektrum FFT EC bersih (Sesi {label_sesi_uji} — data uji filter)",
           xlabel="Frekuensi (Hz)", ylabel="Amplitudo EC (satuan data)")
    ax.legend(fontsize=8); ax.grid(alpha=.3)
    simpan_grafik("04_spektrum_fft_ec.png")

    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    for ax, metode in zip(axes.flat, ["Moving average", "Median", "Butterworth", "Savitzky-Golay"]):
        for nama in skenario:
            bagian = hasil_filter[(hasil_filter["filter"] == metode) & (hasil_filter["skenario"] == nama)]
            ax.plot(bagian["parameter"], bagian["rmse_filter"], marker="o", label=nama)
        ax.set(title=metode, xlabel="Cutoff (Hz)" if metode == "Butterworth" else "Jendela (sampel)", ylabel="RMSE EC (satuan data)")
        ax.grid(alpha=.3); ax.legend()
    simpan_grafik("05_rmse_parameter_ec.png")

    fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
    for ax, nama in zip(axes, skenario):
        plot_per_sesi(ax, df_uji, hasil_sinyal[nama + "_bernoise"], "EC bernoise", alpha=.25)
        plot_per_sesi(ax, df_uji, hasil_sinyal["ec_bersih"], "Acuan EC", alpha=.7)
        plot_per_sesi(ax, df_uji, hasil_sinyal[nama + "_filter_terbaik"], "Filter terbaik", linewidth=1)
        ax.set(title=f"{nama} (Sesi {label_sesi_uji})", ylabel="EC (satuan data)"); ax.legend(); ax.grid(alpha=.3)
    axes[-1].set_xlabel("Waktu UTC (ruang kosong = tidak ada sampel)")
    simpan_grafik("06_perbandingan_sinyal_ec.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    posisi = np.arange(len(terbaik))
    ax.bar(posisi - .2, terbaik["rmse_awal"], .4, label="Sebelum filter")
    ax.bar(posisi + .2, terbaik["rmse_filter"], .4, label="Filter terbaik")
    ax.set_xticks(posisi, terbaik["skenario"])
    ax.set(title=f"RMSE EC terbaik tiap skenario (Sesi {label_sesi_uji}, n={len(df_uji)})",
           xlabel="Skenario noise", ylabel="RMSE EC (satuan data)")
    ax.legend()
    simpan_grafik("07_rmse_skenario_ec.png")

    # Data acuan/asli yang benar-benar dipakai untuk membentuk N1, N2, dan N3.
    fig, axes = plt.subplots(4, 1, figsize=(12, 11), sharex=True)
    plot_per_sesi(axes[0], df_uji, df_uji["ec"], "EC mentah", alpha=.35)
    plot_per_sesi(axes[0], df_uji, df_uji["ec_bersih"], "EC bersih (data asli/acuan)", linewidth=1)
    axes[0].set_title(f"Data asli sebelum penambahan noise (Sesi {label_sesi_uji})")
    axes[0].legend(); axes[0].grid(alpha=.3)
    for ax, nama in zip(axes[1:], skenario):
        plot_per_sesi(ax, df_uji, hasil_sinyal["ec_bersih"], "Data asli/acuan", color="black", linewidth=1)
        plot_per_sesi(ax, df_uji, hasil_sinyal[nama + "_bernoise"], f"{nama} bernoise", alpha=.45, linewidth=.8)
        ax.set_title(f"{nama}: data asli dibandingkan dengan data setelah noise")
        ax.legend(); ax.grid(alpha=.3)
    for ax in axes:
        ax.set_ylabel("EC (satuan data)")
    axes[-1].set_xlabel("Waktu UTC (ruang kosong = tidak ada sampel)")
    simpan_grafik("08_data_asli_dan_N1_N2_N3.png")

    # Bandingkan keluaran terbaik dari masing-masing empat jenis filter.
    warna_filter = {
        "Moving average": "tab:green", "Median": "tab:red",
        "Butterworth": "tab:purple", "Savitzky-Golay": "tab:brown",
    }
    for urutan, nama in enumerate(skenario, 9):
        fig, axes = plt.subplots(2, 2, figsize=(13, 8), sharex=True, sharey=True)
        pilihan_skenario = terbaik_per_metode[terbaik_per_metode["skenario"] == nama]
        for ax, metode in zip(axes.flat, ["Moving average", "Median", "Butterworth", "Savitzky-Golay"]):
            pilihan = pilihan_skenario[pilihan_skenario["filter"] == metode].iloc[0]
            kolom = f"{nama}_{slug_filter[metode]}"
            plot_per_sesi(ax, df_uji, df_uji["ec"], "EC mentah", color="gray", alpha=.18, linewidth=.7)
            plot_per_sesi(ax, df_uji, hasil_sinyal[nama + "_bernoise"], f"{nama} bernoise", color="tab:blue", alpha=.18, linewidth=.7)
            plot_per_sesi(ax, df_uji, hasil_sinyal["ec_bersih"], "Data asli/acuan", color="black", alpha=.75, linewidth=.8)
            plot_per_sesi(ax, df_uji, hasil_sinyal[kolom], "Hasil filter", color=warna_filter[metode], linewidth=1)
            satuan = "Hz" if metode == "Butterworth" else "sampel"
            ax.set_title(f"{metode}: {pilihan['parameter']:g} {satuan} | RMSE {pilihan['rmse_filter']:.3f}")
            ax.set_ylabel("EC (satuan data)"); ax.grid(alpha=.3); ax.legend(fontsize=7)
        axes[-1, 0].set_xlabel("Waktu UTC (jeda tidak disambung)")
        axes[-1, 1].set_xlabel("Waktu UTC (jeda tidak disambung)")
        fig.suptitle(f"{nama} (Sesi {label_sesi_uji}): data mentah, noise, acuan, dan empat hasil filter", fontsize=14)
        simpan_grafik(f"{urutan:02d}_empat_filter_{nama}.png")

    # Perlihatkan 10 sampel sebelum/sesudah setiap pergantian sesi.
    # Sumbu X dipotong (dua panel) supaya titik tidak mepet karena jeda panjang.
    if transisi_rows:
        fig, axes = plt.subplots(
            len(transisi_rows), 2, figsize=(12, 3.2 * len(transisi_rows)),
            sharey="row", squeeze=False, layout="constrained",
        )
        for (ax_kiri, ax_kanan), info in zip(axes, transisi_rows):
            bagian = data_transisi[data_transisi["transisi"] == info["transisi"]].copy()
            waktu = pd.to_datetime(bagian["waktu_rekonstruksi"], utc=True)
            kiri = bagian[bagian["posisi"] < 0]
            kanan = bagian[bagian["posisi"] > 0]
            t_kiri = (waktu[kiri.index] - pd.Timestamp(info["waktu_akhir_utc"])).dt.total_seconds()
            t_kanan = (waktu[kanan.index] - pd.Timestamp(info["waktu_awal_utc"])).dt.total_seconds()
            ax_kiri.plot(t_kiri, kiri["ec_bersih"], "o-", color="tab:blue", label=f"Sesi {info['sesi_sebelum']} (10 sampel terakhir)")
            ax_kanan.plot(t_kanan, kanan["ec_bersih"], "o-", color="tab:orange", label=f"Sesi {info['sesi_sesudah']} (10 sampel pertama)")
            ax_kiri.set(xlabel="Detik sebelum alat mati", ylabel="EC bersih (satuan data)")
            ax_kanan.set(xlabel="Detik setelah alat hidup lagi")
            for ax in (ax_kiri, ax_kanan):
                ax.grid(alpha=.3); ax.legend(fontsize=7, loc="best")
            ax_kiri.spines["right"].set_linestyle((0, (4, 4)))
            ax_kanan.spines["left"].set_linestyle((0, (4, 4)))
            ax_kiri.set_title(
                f"{info['transisi']}: alat mati {info['jeda_detik']:.0f} detik "
                f"(≈ {info['jeda_detik'] / 60:.1f} menit, tidak ada sampel)",
                loc="left", fontsize=10,
            )
        fig.suptitle("Sebelum dan sesudah restart (sumbu waktu dipotong pada jeda)", fontsize=13)
        simpan_grafik("12_transisi_10_sampel.png")

        fig, ax = plt.subplots(figsize=(9, 4.5))
        menit = ringkasan_transisi["jeda_detik"] / 60
        batang = ax.bar(ringkasan_transisi["transisi"], menit, color="tab:blue")
        ax.bar_label(batang, labels=[f"{m:.1f} menit" for m in menit], padding=3, fontsize=9)
        interval_normal = float(np.median(interval_semua))
        ax.set_ylim(0, menit.max() * 1.18)
        ax.set(title="Lama alat mati pada setiap pergantian sesi", xlabel="Pergantian sesi", ylabel="Jeda (menit)")
        ax.text(
            .01, .97, f"Interval normal antarsampel hanya {interval_normal:.2f} detik",
            transform=ax.transAxes, va="top", fontsize=9,
            bbox={"boxstyle": "round", "facecolor": "white", "alpha": .8},
        )
        ax.tick_params(axis="x", rotation=20); ax.grid(axis="y", alpha=.3)
        simpan_grafik("13_jeda_antarsesi.png")

    # Ringkasan: RMSE terbaik dari setiap jenis filter berdampingan per skenario.
    urutan_filter = ["Moving average", "Median", "Butterworth", "Savitzky-Golay"]
    fig, ax = plt.subplots(figsize=(11, 5))
    lebar = .16
    posisi = np.arange(len(skenario))
    awal = [hasil_filter.loc[hasil_filter["skenario"] == n, "rmse_awal"].iloc[0] for n in skenario]
    b = ax.bar(posisi - 2 * lebar, awal, lebar, color="lightgray", edgecolor="gray", label="Tanpa filter")
    ax.bar_label(b, fmt="%.2f", fontsize=8, padding=2)
    for k, metode in enumerate(urutan_filter, -1):
        nilai, teks = [], []
        for n in skenario:
            baris = terbaik_per_metode[(terbaik_per_metode["skenario"] == n) & (terbaik_per_metode["filter"] == metode)].iloc[0]
            nilai.append(baris["rmse_filter"])
            satuan = " Hz" if metode == "Butterworth" else ""
            teks.append(f"{baris['rmse_filter']:.2f}\n({baris['parameter']:g}{satuan})")
        b = ax.bar(posisi + k * lebar, nilai, lebar, color=warna_filter[metode], label=metode)
        ax.bar_label(b, labels=teks, fontsize=7, padding=2)
    for i, n in enumerate(skenario):
        menang = terbaik[terbaik["skenario"] == n].iloc[0]
        ax.text(i, max(awal) * 1.22, f"Terbaik: {menang['filter']}\nturun {menang['penurunan_persen']:.1f}%",
                ha="center", fontsize=9, fontweight="bold")
    ax.set_xticks(posisi, [f"{n}\n{d}" for n, d in zip(skenario, ["Gaussian", "Spike", "Gaussian + spike"])])
    ax.set_ylim(0, max(awal) * 1.4)
    ax.set(title=f"Perbandingan RMSE terbaik keempat filter — Sesi {label_sesi_uji} (makin rendah makin baik)",
           ylabel="RMSE terhadap ec_bersih (satuan data)")
    ax.legend(ncol=5, fontsize=8, loc="upper center", bbox_to_anchor=(.5, -.14))
    ax.grid(axis="y", alpha=.3)
    simpan_grafik("14_perbandingan_empat_filter.png")

    print(f"Jumlah data total: {len(df)} ({df['sesi'].nunique()} sesi) | Data uji filter: {len(df_uji)} (Sesi {label_sesi_uji})")
    if sesi_dikecualikan:
        print(f"Sesi dikecualikan dari uji filter: {sesi_dikecualikan} (jenuh > {batas_jenuh_sesi:g}%)")
    print("\nAudit EC:\n", audit_ec.to_string(index=False))
    print(f"\nSkala S: {skala_ec:.6f} | Gaussian: {gaussian_std:.6f} | Spike: {spike_besar:.6f}")
    print("\nFilter terbaik:\n", terbaik.to_string(index=False))
    print("\nTransisi antarsesi:\n", ringkasan_transisi[["transisi", "jeda_detik", "status"]].to_string(index=False))
    print(f"\nData olahan (CSV) tersimpan di: {DATA_OLAHAN}")
    print(f"Grafik (PNG) tersimpan di: {HASIL}")
    print("Catatan: RMSE mengukur pemulihan terhadap ec_bersih, bukan akurasi fisik EC.")


if __name__ == "__main__":
    try:
        jalankan()
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        print(f"Program berhenti: {exc}", file=sys.stderr)
        sys.exit(1)
