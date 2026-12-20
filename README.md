# Analisis Statistik Nilai Mahasiswa Terenkripsi: Paillier vs CKKS

Program pendukung makalah "Perbandingan Kinerja dan Presisi Paillier dan CKKS pada Analisis Statistik Nilai Mahasiswa yang Menjaga Privasi".

## Menjalankan

```bash
pip install -r requirements.txt
python benchmark.py            # eksperimen penuh -> results.csv (sekitar 15 menit)
python report.py               # grafik di figures/, tabel di tables/
```

Uji cepat: `python benchmark.py --sizes 100 500 --ckks-reps 3 --paillier-reps 100:2 500:2 --out uji.csv`

## Struktur

| Berkas | Isi |
|---|---|
| `data_gen.py` | Data sintetis: normal bivariat terpotong [0, 100], 2 desimal, seed tetap |
| `baseline.py` | Acuan NumPy float64, rumus statistik dari lima jumlah, dan galat (persamaan 18) |
| `common.py` | `RunResult`, `timer`, dan `Analyst` |
| `paillier_scheme.py` | `PaillierOwner`, `PaillierServer`, `run_paillier` (pustaka `phe`, kunci 2048 bit) |
| `ckks_scheme.py` | `CKKSOwner`, `CKKSServer`, `run_ckks` (TenSEAL, N = 8192, modulus [60, 40, 40, 60], skala 2^40) |
| `benchmark.py` | Menjalankan eksperimen dan menulis `results.csv` |
| `report.py` | Grafik PNG dan tabel Markdown/LaTeX dari `results.csv` |

## Alur dan model ancaman

Tiga peran disimulasikan dalam satu proses; semua data antarperan diserialisasi menjadi byte.
`DataOwner` memegang kunci rahasia dan data asli. `ComputeServer` hanya menerima kunci publik/evaluasi dan
ciphertext (pada CKKS, konteks yang dikirim dibuat tanpa kunci rahasia; sudah dicek bahwa dekripsi di sisi pengolah gagal).
`Analyst` membagi dan menarik akar kuadrat setelah dekripsi.

* **Paillier**: pemilik mengenkripsi lima kolom bilangan bulat titik tetap (skala 100): X, Y, X², Y², XY.
  Pengolah hanya menjumlahkan ciphertext per kolom.
* **CKKS**: pemilik mengenkripsi dua kolom (X, Y), masing-masing satu ciphertext (maks. 4.096 slot).
  Pengolah menghitung x·x, y·y, x·y dan `sum()` (rotate-and-add).

## Definisi pengukuran

* Satu ulangan = kunci baru + seluruh alur. Data untuk satu N selalu sama; yang berubah hanya keacakan.
* **Setup** = pembangkitan kunci + serialisasi bahan publik + pemuatannya di pengolah.
  **Enkripsi/Evaluasi/Dekripsi** sudah termasuk serialisasi dan deserialisasi ciphertext pada tahap itu.
* Ukuran = byte hasil serialisasi. Memori puncak tidak diukur.
* Galat relatif terhadap NumPy float64 (rata-rata, variansi dan simpangan baku sampel dengan N-1, korelasi Pearson).
* Jumlah ulangan: CKKS 10 untuk semua N; Paillier 10/5/5/3 untuk N = 100/500/1.000/4.000 (enkripsi Paillier lambat).
  Simpangan baku dari 3 ulangan hanya indikatif.

## Catatan penting

* Waktu absolut bergantung pada mesin (di sini: 2 vCPU, satu utas, Python 3.13, `gmpy2` terpasang sehingga
  `phe` memakai aritmetika bilangan besar yang dipercepat). Tanpa `gmpy2`, Paillier akan jauh lebih lambat.
* Galat Paillier berada pada tingkat galat pembulatan float64 acuan itu sendiri (nol hingga ~10⁻¹⁶), bukan galat skema.
* Galat CKKS pada suku perkalian adalah bias relatif konstan +1,341×10⁻⁷ (identik untuk x·x, y·y, x·y, dan tidak
  bergantung pada N). Nilainya sama dengan 2^40/p − 1 untuk prima 40 bit pertama p = 1099511480321, yaitu rescaling
  membagi dengan p sedangkan skala nominal tetap dianggap 2^40. Pada variansi, bias ini diperbesar oleh pengurangan
  (Σx² − (Σx)²/N), sehingga galat relatifnya sekitar 5×10⁻⁶. Pemilihan bit modulus yang berbeda mengubah besar bias ini.
