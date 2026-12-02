from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.signal import butter, sosfiltfilt, savgol_filter
from scipy.ndimage import median_filter

# Metode CSV/JSON, validasi, statistik dan grafik mengikuti Praktikum 2, 3,
# dan 5; moving average, FFT dan Butterworth mengikuti Praktikum 6.
FOLDER = Path(__file__).resolve().parent
SENSOR = ["ph", "ec", "turbidity", "light"]
WAJIB = ["id", "boot_id", "seq", "uptime_ms", "measured_at", "ph", "ph_mv", "ec", "ec_adc", "turbidity", "turbidity_adc", "ldr_adc", "light"]


def simpan_grafik(nama):
    plt.tight_layout()
    plt.savefig(HASIL / nama, dpi=150)
    plt.close()


def rmse(a, b):
    return float(np.sqrt(np.mean((a - b) ** 2)))


def jalankan():
    global HASIL
    with open(FOLDER / "config.json", encoding="utf-8") as f:
        cfg = json.load(f)
    file_input = FOLDER / cfg["file_input"]
    if not file_input.is_file():
        raise ValueError(f"File CSV tidak ditemukan: {file_input}")
    try:
        df = pd.read_csv(file_input)
    except pd.errors.EmptyDataError:
        raise ValueError("File CSV kosong.")
    if df.empty:
        raise ValueError("File CSV tidak memiliki baris data.")
    kurang = sorted(set(WAJIB) - set(df.columns))
    if kurang:
        raise ValueError("Kolom wajib tidak ditemukan: " + ", ".join(kurang))
    print(f"Sumber data: {file_input.name}")
    if "calibration_version" in df.columns:
        versi = df["calibration_version"].dropna().astype(str).unique()
        print("Label kalibrasi pada CSV:", ", ".join(versi))
    HASIL = FOLDER / cfg["folder_hasil"]
    HASIL.mkdir(parents=True, exist_ok=True)
    for kolom in ["seq", "uptime_ms", "ph", "ph_mv", "ec", "ec_adc", "turbidity", "turbidity_adc", "ldr_adc", "light"]:
        df[kolom] = pd.to_numeric(df[kolom], errors="coerce")
    df["waktu_asli"] = pd.to_datetime(df["measured_at"], utc=True, errors="coerce")
    # Pertahankan urutan asli; setiap perubahan boot memulai sesi baru.
    df["sesi"] = df["boot_id"].ne(df["boot_id"].shift()).cumsum()
    df["waktu_rekonstruksi"] = df["waktu_asli"].copy()
    df["waktu_diisi"] = False
    sesi_info = []
    for sesi, g in df.groupby("sesi", sort=False):
        valid = g.dropna(subset=["waktu_asli", "uptime_ms"])
        if valid.empty:
            sesi_info.append({"sesi": int(sesi), "jumlah": len(g), "catatan": "Tidak ada acuan waktu"})
            continue
        # Median offset mengurangi dampak pembulatan timestamp hingga satu detik.
        offset = (valid["waktu_asli"].dt.as_unit("ms").astype("int64") - valid["uptime_ms"]).median()
        pred = pd.to_datetime(offset + g["uptime_ms"], unit="ms", utc=True)
        kosong = g["waktu_asli"].isna() & pred.notna()
        df.loc[g.index[kosong], "waktu_rekonstruksi"] = pred[kosong]
        df.loc[g.index[kosong], "waktu_diisi"] = True
        error = (pred[valid.index] - valid["waktu_asli"]).dt.total_seconds()
        delta = g["uptime_ms"].diff() / 1000
        sesi_info.append({"sesi": int(sesi), "boot_id": str(g["boot_id"].iloc[0]), "jumlah": len(g),
                          "awal_utc": str(df.loc[g.index, "waktu_rekonstruksi"].min()),
                          "akhir_utc": str(df.loc[g.index, "waktu_rekonstruksi"].max()),
                          "interval_median_s": float(delta[delta > 0].median()),
                          "rmse_rekonstruksi_s": rmse(error.to_numpy(), np.zeros(len(error))),
                          "seq_tidak_berurutan": int((g["seq"].diff().dropna() != 1).sum()),
                          "waktu_diisi": int(kosong.sum())})
    df["ph_valid"] = df["ph"].between(1, 14) & (df["ph_mv"] >= 50)
    df["ec_valid"] = df["ec"].notna() & df["ec_adc"].between(0, 4094)
    df["turbidity_valid"] = df["turbidity"].notna() & df["turbidity_adc"].between(0, 4094)
    df["light_valid"] = df["light"].notna() & df["ldr_adc"].between(0, 4094)
    df["light_outlier"] = False
    df["light_bersih"] = np.nan
    # Hampel: median lokal dan MAD lokal; nilai ditandai, salinan diganti median.
    w = int(cfg["hampel_window"])
    if w < 3 or w % 2 == 0:
        raise ValueError("hampel_window harus bilangan ganjil minimal 3.")
    for _, g in df.groupby("sesi", sort=False):
        x = g["light"].where(g["light_valid"])
        median = x.rolling(w, center=True, min_periods=1).median()
        def mad_lokal(a):
            return np.nanmedian(np.abs(a - np.nanmedian(a))) if np.isfinite(a).any() else np.nan
        mad = x.rolling(w, center=True, min_periods=1).apply(mad_lokal, raw=True)
        beda = (x - median).abs()
        flag = (beda > cfg["hampel_sigma"] * 1.4826 * mad) & (mad > 0)
        bersih = x.mask(flag, median).interpolate(limit_direction="both")
        df.loc[g.index, "light_outlier"] = flag.fillna(False)
        df.loc[g.index, "light_bersih"] = bersih
    audit = pd.DataFrame([{"sensor": s, "jumlah_valid": int(df[s + "_valid"].sum()),
                           "jumlah_total": len(df), "persen_valid": 100 * df[s + "_valid"].mean()} for s in SENSOR])
    log = [{"langkah": "Waktu kosong/tidak terbaca", "jumlah": int(df["waktu_asli"].isna().sum()), "alasan": "Tanggal tidak tersedia atau tidak dapat dibaca"},
           {"langkah": "Waktu direkonstruksi", "jumlah": int(df["waktu_diisi"].sum()), "alasan": "Offset waktu terhadap uptime per sesi"},
           {"langkah": "pH tidak valid", "jumlah": int((~df.ph_valid).sum()), "alasan": "pH di luar 1-14, ph_mv < 50, atau nilai kosong"},
           {"langkah": "EC tidak valid", "jumlah": int((~df.ec_valid).sum()), "alasan": "ADC jenuh/tidak valid atau EC kosong"},
           {"langkah": "Kekeruhan tidak valid", "jumlah": int((~df.turbidity_valid).sum()), "alasan": "ADC jenuh/tidak valid atau nilai kosong"},
           {"langkah": "Cahaya tidak valid", "jumlah": int((~df.light_valid).sum()), "alasan": "ADC jenuh/tidak valid atau nilai kosong"},
           {"langkah": "Outlier cahaya", "jumlah": int(df.light_outlier.sum()), "alasan": "Hampel; diganti median hanya pada salinan bersih"}]
    df.to_csv(HASIL / "data_hasil_audit.csv", index=False)
    audit.to_csv(HASIL / "validitas_sensor.csv", index=False)
    pd.DataFrame(log).to_csv(HASIL / "log_pembersihan.csv", index=False)
    pd.DataFrame(sesi_info).to_csv(HASIL / "ringkasan_sesi.csv", index=False)

    # Perbandingan filter di tiap sesi; satu realisasi noise per skenario.
    rng = np.random.default_rng(cfg["seed"])
    kelompok = [g for _, g in df.groupby("sesi", sort=False)]
    acuan = [g.light_bersih.to_numpy(dtype=float) for g in kelompok]
    if any(not np.isfinite(x).all() for x in acuan):
        raise ValueError("Ada sesi tanpa data cahaya valid untuk analisis filter.")
    interval = [np.median(np.diff(g.uptime_ms.to_numpy()) / 1000) for g in kelompok]
    if any(not np.isfinite(d) or d <= 0 for d in interval):
        raise ValueError("Interval uptime per sesi tidak valid.")
    skenario = {}
    for nama in ["N1", "N2", "N3"]:
        hasil_noise = []
        for x in acuan:
            noise = np.zeros(len(x))
            if nama in ("N1", "N3"):
                noise += rng.normal(0, cfg["noise_gaussian_std"], len(x))
            if nama in ("N2", "N3"):
                n = round(len(x) * cfg["spike_persen"] / 100)
                idx = rng.choice(len(x), size=n, replace=False)
                noise[idx] += rng.choice([-1, 1], size=n) * cfg["spike_besar"]
            hasil_noise.append(x + noise)
        skenario[nama] = hasil_noise
    # Empat metode dibandingkan dengan beberapa parameter.
    # Moving average: setiap sampel diganti rata-rata nilai di jendela sekitarnya.
    parameter = [("Moving average", int(v)) for v in cfg["moving_average_windows"]]
    # Median filter: setiap sampel diganti median jendela; kuat terhadap spike.
    parameter += [("Median", int(v)) for v in cfg["median_windows"]]
    # Butterworth low-pass: melewatkan frekuensi rendah dan meredam frekuensi tinggi.
    parameter += [("Butterworth", float(v)) for v in cfg["butterworth_cutoffs_hz"]]
    # Savitzky-Golay: mencocokkan polinom lokal untuk menghaluskan tanpa
    # terlalu menghilangkan bentuk puncak/lembah sinyal.
    parameter += [("Savitzky-Golay", int(v)) for v in cfg["savgol_windows"]]
    def filter_sesi(x, metode, nilai, dt):
        if metode == "Butterworth":
            fs = 1 / dt
            if not 0 < nilai < fs / 2:
                raise ValueError(f"Cutoff {nilai} Hz harus di bawah Nyquist {fs/2:.4f} Hz.")
            # sosfiltfilt menerapkan filter maju-mundur sehingga tidak
            # menambahkan pergeseran fase pada sinyal.
            return sosfiltfilt(butter(4, nilai, fs=fs, output="sos"), x)
        if nilai % 2 != 1 or nilai < 3 or nilai > len(x):
            raise ValueError(f"Jendela {nilai} tidak sesuai panjang sesi {len(x)}.")
        if metode == "Moving average":
            # center=True memakai sampel sebelum dan sesudah titik tengah.
            return pd.Series(x).rolling(nilai, center=True, min_periods=1).mean().to_numpy()
        if metode == "Median":
            # mode nearest memperlakukan tepi dengan mengulang nilai terdekat.
            return median_filter(x, size=nilai, mode="nearest")
        # Savitzky-Golay orde 3 pada jendela ganjil yang dipilih di config.json.
        return savgol_filter(x, nilai, 3)
    rows, keluaran = [], {}
    target = np.concatenate(acuan)
    for nama, data in skenario.items():
        baseline = rmse(np.concatenate(data), target)
        for metode, nilai in parameter:
            try:
                ys = [filter_sesi(x, metode, nilai, dt) for x, dt in zip(data, interval)]
            except ValueError as e:
                raise ValueError(f"Filter {metode} parameter {nilai}: {e}") from e
            # RMSE mengukur jarak hasil filter terhadap sinyal acuan yang sama.
            nilai_rmse = rmse(np.concatenate(ys), target)
            rows.append({"skenario": nama, "filter": metode, "parameter": nilai,
                         "rmse_awal": baseline, "rmse_filter": nilai_rmse,
                         "penurunan_persen": 100 * (baseline - nilai_rmse) / baseline if baseline else 0})
            keluaran[(nama, metode, nilai)] = np.concatenate(ys)
    hasil_filter = pd.DataFrame(rows)
    terbaik = hasil_filter.loc[hasil_filter.groupby("skenario").rmse_filter.idxmin()].copy()
    terbaik["target_25_persen"] = terbaik.penurunan_persen >= 25
    hasil_filter.to_csv(HASIL / "hasil_perbandingan_filter.csv", index=False)
    terbaik.to_csv(HASIL / "filter_terbaik.csv", index=False)
    hasil_sinyal = df[["id", "sesi", "waktu_rekonstruksi", "light", "light_bersih"]].copy()
    for nama in skenario:
        r = terbaik[terbaik.skenario == nama].iloc[0]
        hasil_sinyal[nama + "_bernoise"] = np.concatenate(skenario[nama])
        hasil_sinyal[nama + "_filter_terbaik"] = keluaran[(nama, r["filter"], r["parameter"])]
    hasil_sinyal.to_csv(HASIL / "sinyal_perbandingan.csv", index=False)

    fig, ax = plt.subplots(figsize=(11, 4))
    for i, g in df.groupby("sesi", sort=False):
        ax.plot(g.waktu_rekonstruksi, np.full(len(g), i), '.', markersize=1, label=f"Sesi {i}")
    ax.set(title="Linimasa sesi dan jeda", xlabel="Waktu UTC", ylabel="Sesi")
    ax.grid(alpha=.3); simpan_grafik("01_timeline_sesi.png")
    fig, ax = plt.subplots(figsize=(7, 4)); ax.bar(audit.sensor, audit.persen_valid)
    ax.set(title="Validitas berdasarkan aturan audit", xlabel="Sensor", ylabel="Data valid (%)", ylim=(0, 105)); simpan_grafik("02_validitas_sensor.png")
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(df.index, df.light, alpha=.5, label="Mentah"); ax.plot(df.index, df.light_bersih, label="Bersih", linewidth=1)
    ax.set(title="Sinyal cahaya sebelum dan sesudah pembersihan", xlabel="Nomor baris", ylabel="Cahaya (satuan data)"); ax.legend(); ax.grid(alpha=.3); simpan_grafik("03_cahaya_bersih.png")
    fig, ax = plt.subplots(figsize=(9, 4))
    for i, (x, dt) in enumerate(zip(acuan, interval), 1):
        f = np.fft.rfftfreq(len(x), dt); amplitudo = np.abs(np.fft.rfft(x - x.mean())) * 2 / len(x)
        ax.plot(f, amplitudo, label=f"Sesi {i}", alpha=.7)
    for cutoff in sorted(terbaik.loc[terbaik['filter'] == 'Butterworth', 'parameter'].unique()):
        ax.axvline(cutoff, linestyle='--', color='black', label=f'Cutoff terpilih {cutoff:g} Hz')
    ax.set(title="Spektrum FFT cahaya bersih per sesi", xlabel="Frekuensi (Hz)", ylabel="Amplitudo (satuan data)"); ax.legend(fontsize=7); ax.grid(alpha=.3); simpan_grafik("04_spektrum_fft.png")
    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    for ax, metode in zip(axes.flat, ["Moving average", "Median", "Butterworth", "Savitzky-Golay"]):
        for nama in skenario:
            d = hasil_filter[(hasil_filter['filter'] == metode) & (hasil_filter.skenario == nama)]
            ax.plot(d.parameter, d.rmse_filter, marker='o', label=nama)
        ax.set(title=metode, xlabel="Cutoff (Hz)" if metode == "Butterworth" else "Jendela (sampel)", ylabel="RMSE (satuan cahaya)"); ax.grid(alpha=.3); ax.legend()
    simpan_grafik("05_rmse_parameter.png")
    fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
    for ax, nama in zip(axes, skenario):
        ax.plot(hasil_sinyal.index, hasil_sinyal[nama + "_bernoise"], alpha=.25, label="Bernoise")
        ax.plot(hasil_sinyal.index, hasil_sinyal.light_bersih, alpha=.7, label="Acuan")
        ax.plot(hasil_sinyal.index, hasil_sinyal[nama + "_filter_terbaik"], label="Filter terbaik", linewidth=1)
        ax.set(title=nama, ylabel="Cahaya (satuan data)"); ax.legend(); ax.grid(alpha=.3)
    axes[-1].set_xlabel("Nomor baris"); simpan_grafik("06_perbandingan_sinyal.png")
    fig, ax = plt.subplots(figsize=(8, 4)); pos = np.arange(len(terbaik))
    ax.bar(pos - .2, terbaik.rmse_awal, .4, label="Sebelum filter"); ax.bar(pos + .2, terbaik.rmse_filter, .4, label="Filter terbaik")
    ax.set_xticks(pos, terbaik.skenario); ax.set(title="RMSE terbaik tiap skenario", xlabel="Skenario noise", ylabel="RMSE (satuan cahaya)"); ax.legend(); simpan_grafik("07_rmse_skenario.png")
    print("Jumlah data:", len(df), "| Jumlah sesi:", df.sesi.nunique())
    print("\nValiditas sensor (%):\n", audit.to_string(index=False))
    print("\nFilter terbaik:\n", terbaik.to_string(index=False))
    print(f"\nHasil tersimpan di: {HASIL}")
    print("Catatan: acuan mengandung noise sensor; RMSE hanya mengukur pemulihan terhadap acuan tersebut.")


if __name__ == "__main__":
    try:
        jalankan()
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"Program berhenti: {e}", file=sys.stderr)
        sys.exit(1)
