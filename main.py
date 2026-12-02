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
    if nilai % 2 != 1 or nilai < 3 or nilai > len(x):
        raise ValueError(f"jendela {nilai} tidak sesuai panjang sesi {len(x)}")
    if metode == "Moving average":
        return pd.Series(x).rolling(nilai, center=True, min_periods=1).mean().to_numpy()
    if metode == "Median":
        return median_filter(x, size=nilai, mode="nearest")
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

    # Aturan proposal: EC harus terhingga dan ADC 0-4094; 4095 dianggap jenuh.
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

    hasil_sinyal = df[["id", "sesi", "waktu_rekonstruksi", "ec", "ec_adc", "ec_mv", "ec_valid", "ec_outlier", "ec_diisi", "ec_bersih"]].copy()
    for nama in skenario:
        baris = terbaik[terbaik["skenario"] == nama].iloc[0]
        hasil_sinyal[nama + "_bernoise"] = np.concatenate(skenario[nama])
        hasil_sinyal[nama + "_filter_terbaik"] = keluaran[(nama, baris["filter"], baris["parameter"])]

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
    hasil_sinyal.to_csv(HASIL / "sinyal_perbandingan_ec.csv", index=False)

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
    ax.plot(df.index, df["ec"], alpha=.5, label="EC mentah")
    ax.plot(df.index, df["ec_bersih"], label="EC bersih", linewidth=1)
    ax.set(title="Sinyal EC sebelum dan sesudah pembersihan", xlabel="Nomor baris", ylabel="EC (satuan data)")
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
        ax.plot(hasil_sinyal.index, hasil_sinyal[nama + "_bernoise"], alpha=.25, label="EC bernoise")
        ax.plot(hasil_sinyal.index, hasil_sinyal["ec_bersih"], alpha=.7, label="Acuan EC")
        ax.plot(hasil_sinyal.index, hasil_sinyal[nama + "_filter_terbaik"], label="Filter terbaik", linewidth=1)
        ax.set(title=nama, ylabel="EC"); ax.legend(); ax.grid(alpha=.3)
    axes[-1].set_xlabel("Nomor baris")
    simpan_grafik("06_perbandingan_sinyal_ec.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    posisi = np.arange(len(terbaik))
    ax.bar(posisi - .2, terbaik["rmse_awal"], .4, label="Sebelum filter")
    ax.bar(posisi + .2, terbaik["rmse_filter"], .4, label="Filter terbaik")
    ax.set_xticks(posisi, terbaik["skenario"])
    ax.set(title="RMSE EC terbaik tiap skenario", xlabel="Skenario noise", ylabel="RMSE EC")
    ax.legend()
    simpan_grafik("07_rmse_skenario_ec.png")

    print(f"Jumlah data: {len(df)} | Jumlah sesi: {df['sesi'].nunique()}")
    print("\nAudit EC:\n", audit_ec.to_string(index=False))
    print(f"\nSkala S: {skala_ec:.6f} | Gaussian: {gaussian_std:.6f} | Spike: {spike_besar:.6f}")
    print("\nFilter terbaik:\n", terbaik.to_string(index=False))
    print(f"\nHasil tersimpan di: {HASIL}")
    print("Catatan: RMSE mengukur pemulihan terhadap ec_bersih, bukan akurasi fisik EC.")


if __name__ == "__main__":
    try:
        jalankan()
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        print(f"Program berhenti: {exc}", file=sys.stderr)
        sys.exit(1)
