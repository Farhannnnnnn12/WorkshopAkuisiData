# Proyek UAS: Audit dan Pemilihan Filter Sinyal EC

Implementasi ini mengikuti **Proposal Workshop Akuisisi Data - Kelompok 4 - Revisi EC**. Sinyal utama seluruh tahap pembersihan, penambahan noise, FFT, pemilihan filter, dan evaluasi RMSE adalah `ec` (`ec`, `ec_adc`, `ec_mv`), bukan `light`.

## Struktur direktori

```text
WorkshopAkuisiData/
├── README.md          # cara menjalankan, versi Python, library
├── config.json        # parameter audit, noise, dan filter
├── requirements.txt   # daftar library Python beserta versinya
├── laporan.pdf        # laporan akhir proyek
├── data_mentah/       # data asli, tidak diubah
├── data_olahan/       # CSV hasil pembersihan dan analisis (13 CSV)
├── kode/              # skrip utama (main.py)
├── hasil/             # grafik dan gambar PNG (15 PNG)
└── dokumen/           # arsip presentasi dan proposal
```

## Versi Python dan library

- **Python:** `3.14.4` (kompatibel dengan Python 3.10+)
- **Library** ([requirements.txt](requirements.txt)):
  - `matplotlib==3.11.2`
  - `numpy==2.5.2`
  - `pandas==3.0.5`
  - `scipy==1.18.0`
  - `python-pptx==1.0.2`
  - `python-docx==1.2.0`
  - `reportlab==5.1.3`

## Cara menjalankan

```bash
python -m pip install -r requirements.txt
python kode/main.py
```

Input aktif ditentukan oleh `config.json` (`data_mentah/Data sensor baru.csv`). Semua keluaran CSV disimpan di `data_olahan/` dan seluruh grafik PNG disimpan di `hasil/`.

## Alur analisis EC

1. Memeriksa kolom EC dan metadata yang diperlukan.
2. Membentuk sesi dari perubahan `boot_id` tanpa mengubah urutan rekaman.
3. Merekonstruksi `measured_at` yang kosong dari `uptime_ms` pada sesi yang sama (interpolasi linear untuk celah di tengah, ekstrapolasi linear dari 30 sampel valid terdekat pada tepi sesi agar pergeseran jam ikut terhitung).
4. Menandai EC jenuh jika `ec_adc = 4095` atau `ec_mv >= 3300 mV` (batas tegangan referensi ADC 3,3 V). Sesi dengan persentase jenuh melebihi `max_jenuh_persen_sesi` (10%) tetap diaudit tetapi dikecualikan dari uji filter/RMSE.
5. Mendeteksi outlier EC per sesi dengan Hampel 21 sampel dan ambang `3 x 1,4826 x MAD`. Penggantian hanya dilakukan pada `ec_bersih`; data mentah dipertahankan.
6. Menghitung simpangan baku sampel `S` dari gabungan `ec_bersih` pada sesi uji (Sesi 1–5, 2.225 sampel).
7. Membuat tiga skenario dengan seed 42: N1 Gaussian `sigma = 0,5S`, N2 spike `plus/minus 2,5S` pada sekitar 5% sampel per sesi, dan N3 gabungan keduanya.
8. Membandingkan moving average, median, Butterworth orde 4, dan Savitzky-Golay orde 3 secara terpisah pada setiap sesi.
9. Memilih parameter dengan RMSE gabungan terkecil terhadap `ec_bersih` dan melaporkan RMSE per sesi sebagai data pendamping.

## Hasil saat ini

Dataset memiliki 5.000 baris, 6 sesi, dan label `calibration_version = data-ec-v1`.

- EC valid menurut aturan audit: 4.412/5.000 atau 88,24% (Sesi 1–5: 100%, Sesi 6: 78,81%).
- Sinyal EC jenuh (`ec_mv >= 3300 mV`): 588 titik, seluruhnya di Sesi 6 (21,19%). Karena melebihi ambang 10%, Sesi 6 tetap diaudit tetapi dikecualikan dari uji filter/RMSE.
- Outlier Hampel EC: 389 titik (aturan statistik, bukan bukti bahwa semua pengukuran fisik pasti salah).
- Data uji filter: 2.225 sampel (Sesi 1–5), simpangan baku acuan `S`: 10,738143 satuan data EC.
- N1 (Gaussian): moving average 31, RMSE 5,349491 menjadi 1,809459; turun 66,18%.
- N2 (spike): median 5, RMSE 5,996056 menjadi 1,298228; turun 78,35%.
- N3 (gabungan): moving average 41, RMSE 7,908010 menjadi 2,026056; turun 74,38%.

Ketiga skenario melampaui target rancangan penurunan RMSE minimal 25% pada realisasi noise ini.

## Batas interpretasi

- `ec_bersih` adalah acuan internal yang masih mungkin mengandung noise dan bias sensor. RMSE tidak mengukur akurasi terhadap EC air sebenarnya.
- Kelolosan aturan `ec_adc` tidak membuktikan kalibrasi fisik perangkat. Satuan fisik harus dikonfirmasi dari konfigurasi dan catatan kalibrasi alat; sebelum itu hasil disebut satuan data EC.
- Noise N1-N3 merupakan rancangan eksperimen, bukan estimasi noise bawaan sensor.
- Pemilihan dan penilaian filter memakai dataset serta realisasi noise yang sama, sehingga belum membuktikan generalisasi ke rekaman lain.
- Sesi 6 mengalami pergeseran jam terhadap `uptime_ms` sekitar 290 detik serta 588 sampel jenuh di 3,3 V (21,19%). Rekonstruksi waktu tepi sesi sudah memakai ekstrapolasi linear dari 30 sampel valid terdekat, dan Sesi 6 dikecualikan dari uji filter/RMSE agar evaluasi tidak bias.
- FFT dan Butterworth memakai interval median tiap sesi; interpretasinya mengasumsikan sampling cukup mendekati seragam.
