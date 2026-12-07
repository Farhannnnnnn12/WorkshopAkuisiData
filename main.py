from pathlib import Path
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.ndimage import median_filter
from scipy.signal import butter, savgol_filter, sosfiltfilt


FOLDER = Path(__file__).resolve().parent
WAJIB = [
    "id", "device_id", "boot_id", "seq", "uptime_ms", "measured_at",
    "ec", "ec_adc", "ec_mv", "calibration_version",
]


def simpan_grafik(nama):
    plt.tight_layout()
    plt.savefig(HASIL / nama, dpi=150)
    plt.close()


def plot_per_sesi(ax, df, nilai, label, **kwargs):
    """Plot berbasis waktu tanpa menarik garis melewati jeda antarsesi."""
    nilai = np.asarray(nilai)
    warna = kwargs.pop("color", None)
    if warna is None:
        warna = ax._get_lines.get_next_color()
    for urutan, (_, g) in enumerate(df.groupby("sesi", sort=False)):
        posisi = df.index.get_indexer(g.index)
        ax.plot(
            g["waktu_rekonstruksi"], nilai[posisi],
            label=label if urutan == 0 else "_nolegend_", color=warna, **kwargs,
        )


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
        offset = (waktu_ms - valid_waktu["uptime_ms"]).median()
        prediksi = pd.to_datetime(offset + g["uptime_ms"], unit="ms", utc=True)
        kosong = g["waktu_asli"].isna() & prediksi.notna()
        df.loc[g.index[kosong], "waktu_rekonstruksi"] = prediksi[kosong]
        df.loc[g.index[kosong], "waktu_diisi"] = True
        error = (prediksi[valid_waktu.index] - valid_waktu["waktu_asli"]).dt.total_seconds()
        delta = g["uptime_ms"].diff() / 1000
        sesi_info.append({
            "sesi": int(sesi),
            "boot_id": str(g["boot_id"].iloc[0]),
            "jumlah": len(g),
            "awal_utc": str(df.loc[g.index, "waktu_rekonstruksi"].min()),
            "akhir_utc": str(df.loc[g.index, "waktu_rekonstruksi"].max()),
            "interval_median_s": float(delta[delta > 0].median()),
            "rmse_rekonstruksi_s": rmse(error, np.zeros(len(error))),
            "seq_tidak_berurutan": int((g["seq"].diff().dropna() != 1).sum()),
            "waktu_diisi": int(kosong.sum()),
        })


    df["ec_valid"] = (
        np.isfinite(df["ec"]) & np.isfinite(df["ec_adc"])
        & df["ec_adc"].between(0, 4094)
    )
    df["ec_adc_jenuh"] = df["ec_adc"].eq(4095)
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

    audit_ec = pd.DataFrame([{
        "sensor": "EC",
        "jumlah_total": len(df),
        "jumlah_valid": int(df["ec_valid"].sum()),
        "persen_valid": 100 * df["ec_valid"].mean(),
        "nilai_kosong_atau_nonfinite": int((~np.isfinite(df["ec"])).sum()),
        "adc_jenuh_4095": int(df["ec_adc_jenuh"].sum()),
        "adc_lain_di_luar_rentang": int((df["ec_adc"].notna() & ~df["ec_adc"].between(0, 4095)).sum()),
        "outlier_hampel": int(df["ec_outlier"].sum()),
        "nilai_diinterpolasi": int(df["ec_diisi"].sum()),
    }])
    log = [
        {"langkah": "Waktu kosong/tidak terbaca", "jumlah": int(df["waktu_asli"].isna().sum()), "alasan": "Tanggal tidak tersedia atau tidak dapat dibaca"},
        {"langkah": "Waktu direkonstruksi", "jumlah": int(df["waktu_diisi"].sum()), "alasan": "Offset median waktu terhadap uptime per sesi"},
        {"langkah": "EC kosong/nonfinite", "jumlah": int((~np.isfinite(df["ec"])).sum()), "alasan": "Nilai EC kosong atau bukan angka terhingga"},
        {"langkah": "ADC EC jenuh", "jumlah": int(df["ec_adc_jenuh"].sum()), "alasan": "ec_adc bernilai 4095"},
        {"langkah": "EC tidak valid lainnya", "jumlah": int((~df["ec_valid"] & ~df["ec_adc_jenuh"] & np.isfinite(df["ec"])).sum()), "alasan": "ec_adc kosong atau di luar 0-4094"},
        {"langkah": "Outlier EC", "jumlah": int(df["ec_outlier"].sum()), "alasan": "Hampel per sesi; diganti median hanya pada ec_bersih"},
        {"langkah": "EC diinterpolasi", "jumlah": int(df["ec_diisi"].sum()), "alasan": f"Hanya celah internal hingga {max_gap} sampel"},
    ]

    if df["ec_bersih"].isna().any():
        jumlah = int(df["ec_bersih"].isna().sum())
        raise ValueError(f"Ada {jumlah} nilai ec_bersih kosong; evaluasi segmen sebelum menjalankan filter.")

    kelompok = [g for _, g in df.groupby("sesi", sort=False)]
    acuan = [g["ec_bersih"].to_numpy(dtype=float) for g in kelompok]
    interval = [np.median(np.diff(g["uptime_ms"].to_numpy(dtype=float)) / 1000) for g in kelompok]
    if any(not np.isfinite(dt) or dt <= 0 for dt in interval):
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
            for nomor_sesi, (awal, hasil, acuan_sesi) in enumerate(zip(data_noise, hasil_sesi, acuan), 1):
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

    hasil_sinyal = df[["id", "sesi", "waktu_rekonstruksi", "ec", "ec_adc", "ec_mv", "ec_valid", "ec_outlier", "ec_diisi", "ec_bersih"]].copy()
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
    for nomor in range(len(kelompok) - 1):
        sebelum = kelompok[nomor]
        sesudah = kelompok[nomor + 1]
        akhir = sebelum.iloc[-1]
        awal = sesudah.iloc[0]
        waktu_akhir = df.loc[akhir.name, "waktu_rekonstruksi"]
        waktu_awal = df.loc[awal.name, "waktu_rekonstruksi"]
        jeda_s = (waktu_awal - waktu_akhir).total_seconds()
        interval_acuan = float(np.median([interval[nomor], interval[nomor + 1]]))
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
        "jumlah_sesi": df["sesi"].nunique(),
        "ec_min_bersih": float(df["ec_bersih"].min()),
        "ec_max_bersih": float(df["ec_bersih"].max()),
        "simpangan_baku_s": skala_ec,
        "gaussian_std_0_5s": gaussian_std,
        "spike_2_5s": spike_besar,
        "seed": cfg["seed"],
        "calibration_version": ", ".join(versi),
    }])

    df.to_csv(HASIL / "data_hasil_audit.csv", index=False)
    audit_ec.to_csv(HASIL / "audit_ec.csv", index=False)
    validitas_sesi.to_csv(HASIL / "validitas_ec_per_sesi.csv", index=False)
    pd.DataFrame(log).to_csv(HASIL / "log_pembersihan_ec.csv", index=False)
    pd.DataFrame(sesi_info).to_csv(HASIL / "ringkasan_sesi.csv", index=False)
    ringkasan_ec.to_csv(HASIL / "ringkasan_ec.csv", index=False)
    hasil_filter.to_csv(HASIL / "hasil_perbandingan_filter_ec.csv", index=False)
    hasil_filter_sesi.to_csv(HASIL / "hasil_perbandingan_filter_ec_per_sesi.csv", index=False)
    terbaik.to_csv(HASIL / "filter_terbaik_ec.csv", index=False)
    terbaik_per_metode.to_csv(HASIL / "filter_terbaik_per_metode_ec.csv", index=False)
    hasil_sinyal.to_csv(HASIL / "sinyal_perbandingan_ec.csv", index=False)
    ringkasan_transisi.to_csv(HASIL / "ringkasan_transisi_sesi.csv", index=False)
    data_transisi.to_csv(HASIL / "data_transisi_10_sampel.csv", index=False)

    fig, ax = plt.subplots(figsize=(11, 4))
    for sesi, g in df.groupby("sesi", sort=False):
        ax.plot(g["waktu_rekonstruksi"], np.full(len(g), sesi), ".", markersize=1, label=f"Sesi {sesi}")
    ax.set(title="Linimasa sesi dan jeda", xlabel="Waktu UTC", ylabel="Sesi")
    ax.grid(alpha=.3)
    simpan_grafik("01_timeline_sesi.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(validitas_sesi["sesi"].astype(str), validitas_sesi["persen_valid"])
    ax.set(title="Validitas EC per sesi", xlabel="Sesi", ylabel="Data EC valid (%)", ylim=(0, 105))
    simpan_grafik("02_validitas_ec_per_sesi.png")

    fig, ax = plt.subplots(figsize=(11, 4))
    plot_per_sesi(ax, df, df["ec"], "EC mentah", alpha=.5)
    plot_per_sesi(ax, df, df["ec_bersih"], "EC bersih", linewidth=1)
    ax.set(title="Sinyal EC sebelum dan sesudah pembersihan", xlabel="Waktu UTC", ylabel="EC (satuan data)")
    ax.legend(); ax.grid(alpha=.3)
    simpan_grafik("03_ec_bersih.png")

    fig, ax = plt.subplots(figsize=(9, 4))
    for nomor, (x, dt) in enumerate(zip(acuan, interval), 1):
        frekuensi = np.fft.rfftfreq(len(x), dt)
        amplitudo = np.abs(np.fft.rfft(x - x.mean())) * 2 / len(x)
        ax.plot(frekuensi, amplitudo, label=f"Sesi {nomor}", alpha=.7)
    for cutoff in sorted(terbaik.loc[terbaik["filter"] == "Butterworth", "parameter"].unique()):
        ax.axvline(cutoff, linestyle="--", color="black", label=f"Cutoff terpilih {cutoff:g} Hz")
    ax.set(title="Spektrum FFT EC bersih per sesi", xlabel="Frekuensi (Hz)", ylabel="Amplitudo EC")
    ax.legend(fontsize=7); ax.grid(alpha=.3)
    simpan_grafik("04_spektrum_fft_ec.png")

    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    for ax, metode in zip(axes.flat, ["Moving average", "Median", "Butterworth", "Savitzky-Golay"]):
        for nama in skenario:
            bagian = hasil_filter[(hasil_filter["filter"] == metode) & (hasil_filter["skenario"] == nama)]
            ax.plot(bagian["parameter"], bagian["rmse_filter"], marker="o", label=nama)
        ax.set(title=metode, xlabel="Cutoff (Hz)" if metode == "Butterworth" else "Jendela (sampel)", ylabel="RMSE EC")
        ax.grid(alpha=.3); ax.legend()
    simpan_grafik("05_rmse_parameter_ec.png")

    fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
    for ax, nama in zip(axes, skenario):
        plot_per_sesi(ax, df, hasil_sinyal[nama + "_bernoise"], "EC bernoise", alpha=.25)
        plot_per_sesi(ax, df, hasil_sinyal["ec_bersih"], "Acuan EC", alpha=.7)
        plot_per_sesi(ax, df, hasil_sinyal[nama + "_filter_terbaik"], "Filter terbaik", linewidth=1)
        ax.set(title=nama, ylabel="EC"); ax.legend(); ax.grid(alpha=.3)
    axes[-1].set_xlabel("Waktu UTC (ruang kosong = tidak ada sampel)")
    simpan_grafik("06_perbandingan_sinyal_ec.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    posisi = np.arange(len(terbaik))
    ax.bar(posisi - .2, terbaik["rmse_awal"], .4, label="Sebelum filter")
    ax.bar(posisi + .2, terbaik["rmse_filter"], .4, label="Filter terbaik")
    ax.set_xticks(posisi, terbaik["skenario"])
    ax.set(title="RMSE EC terbaik tiap skenario", xlabel="Skenario noise", ylabel="RMSE EC")
    ax.legend()
    simpan_grafik("07_rmse_skenario_ec.png")

    # Data acuan/asli yang benar-benar dipakai untuk membentuk N1, N2, dan N3.
    fig, axes = plt.subplots(4, 1, figsize=(12, 11), sharex=True)
    plot_per_sesi(axes[0], df, df["ec"], "EC mentah", alpha=.35)
    plot_per_sesi(axes[0], df, df["ec_bersih"], "EC bersih (data asli/acuan)", linewidth=1)
    axes[0].set_title("Data asli sebelum penambahan noise")
    axes[0].legend(); axes[0].grid(alpha=.3)
    for ax, nama in zip(axes[1:], skenario):
        plot_per_sesi(ax, df, hasil_sinyal["ec_bersih"], "Data asli/acuan", color="black", linewidth=1)
        plot_per_sesi(ax, df, hasil_sinyal[nama + "_bernoise"], f"{nama} bernoise", alpha=.45, linewidth=.8)
        ax.set_title(f"{nama}: data asli dibandingkan dengan data setelah noise")
        ax.legend(); ax.grid(alpha=.3)
    for ax in axes:
        ax.set_ylabel("EC")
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
            plot_per_sesi(ax, df, df["ec"], "EC mentah", color="gray", alpha=.18, linewidth=.7)
            plot_per_sesi(ax, df, hasil_sinyal[nama + "_bernoise"], f"{nama} bernoise", color="tab:blue", alpha=.18, linewidth=.7)
            plot_per_sesi(ax, df, hasil_sinyal["ec_bersih"], "Data asli/acuan", color="black", alpha=.75, linewidth=.8)
            plot_per_sesi(ax, df, hasil_sinyal[kolom], "Hasil filter", color=warna_filter[metode], linewidth=1)
            satuan = "Hz" if metode == "Butterworth" else "sampel"
            ax.set_title(f"{metode}: {pilihan['parameter']:g} {satuan} | RMSE {pilihan['rmse_filter']:.3f}")
            ax.set_ylabel("EC"); ax.grid(alpha=.3); ax.legend(fontsize=7)
        axes[-1, 0].set_xlabel("Waktu UTC (jeda tidak disambung)")
        axes[-1, 1].set_xlabel("Waktu UTC (jeda tidak disambung)")
        fig.suptitle(f"{nama}: data mentah, noise, acuan, dan empat hasil filter", fontsize=14)
        simpan_grafik(f"{urutan:02d}_empat_filter_{nama}.png")

    # Perlihatkan 10 sampel sebelum/sesudah setiap pergantian sesi pada waktu nyata.
    fig, axes = plt.subplots(len(transisi_rows), 1, figsize=(12, 3 * len(transisi_rows)))
    axes = np.atleast_1d(axes)
    for ax, info in zip(axes, transisi_rows):
        bagian = data_transisi[data_transisi["transisi"] == info["transisi"]].copy()
        waktu_nol = pd.Timestamp(info["waktu_akhir_utc"])
        bagian["relatif_s"] = (pd.to_datetime(bagian["waktu_rekonstruksi"], utc=True) - waktu_nol).dt.total_seconds()
        kiri = bagian[bagian["posisi"] < 0]
        kanan = bagian[bagian["posisi"] > 0]
        ax.plot(kiri["relatif_s"], kiri["ec_bersih"], "o-", label=f"Sesi {info['sesi_sebelum']} (T-10 s.d. T-1)")
        ax.plot(kanan["relatif_s"], kanan["ec_bersih"], "o-", label=f"Sesi {info['sesi_sesudah']} (T+1 s.d. T+10)")
        if info["jeda_detik"] > 0:
            ax.axvspan(0, info["jeda_detik"], color="gray", alpha=.18, label="Jeda tanpa sampel")
        ax.set_title(f"{info['transisi']}: {info['jeda_detik']:.3f} detik — {info['status']}")
        ax.set(xlabel="Detik relatif terhadap sampel terakhir sesi sebelumnya", ylabel="EC bersih")
        ax.grid(alpha=.3); ax.legend(fontsize=8)
    simpan_grafik("12_transisi_10_sampel.png")

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(ringkasan_transisi["transisi"], ringkasan_transisi["jeda_detik"])
    ax.axhline(float(np.median(interval)), linestyle="--", color="black", label="Interval normal median")
    ax.set(title="Durasi jeda pada setiap pergantian sesi", xlabel="Pergantian sesi", ylabel="Jeda (detik)")
    ax.tick_params(axis="x", rotation=20); ax.legend(); ax.grid(axis="y", alpha=.3)
    simpan_grafik("13_jeda_antarsesi.png")

    print(f"Jumlah data: {len(df)} | Jumlah sesi: {df['sesi'].nunique()}")
    print("\nAudit EC:\n", audit_ec.to_string(index=False))
    print(f"\nSkala S: {skala_ec:.6f} | Gaussian: {gaussian_std:.6f} | Spike: {spike_besar:.6f}")
    print("\nFilter terbaik:\n", terbaik.to_string(index=False))
    print("\nTransisi antarsesi:\n", ringkasan_transisi[["transisi", "jeda_detik", "status"]].to_string(index=False))
    print(f"\nHasil tersimpan di: {HASIL}")
    print("Catatan: RMSE mengukur pemulihan terhadap ec_bersih, bukan akurasi fisik EC.")


if __name__ == "__main__":
    try:
        jalankan()
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        print(f"Program berhenti: {exc}", file=sys.stderr)
        sys.exit(1)
