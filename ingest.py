import csv, re, sys, json
from collections import defaultdict
import requests
from tqdm import tqdm

# Konfigurasi
ES_URL = "http://localhost:9200"
INDEX  = "stunting-data"
CSV_PATH = "data dummy stunting fix.csv"  # ganti kalau beda lokasi

def slugify(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "na"

def gen_doc_id(Wilayah: str, counters: dict) -> str:
    key = slugify(Wilayah)
    counters[key] += 1
    return f"{key}-{counters[key]:06d}"

def bulk_sender(lines, chunk_size=5000):
    # Bulk upload ke Elasticsearch dalam batch
    for i in range(0, len(lines), chunk_size*2):  # *2 karena action+source
        part = "".join(lines[i:i+chunk_size*2]).encode("utf-8")
        r = requests.post(
            f"{ES_URL}/{INDEX}/_bulk",
            data=part,
            headers={"Content-Type": "application/x-ndjson"}
        )
        r.raise_for_status()
        resp = r.json()
        if resp.get("errors"):
            errs = [item for item in resp["items"] if "error" in item.get("index", {})]
            print(f"⚠️ Bulk had {len(errs)} errors. Example:", errs[:3], file=sys.stderr)

def main():
    # Cek apakah index sudah ada
    r = requests.get(f"{ES_URL}/{INDEX}")
    if r.status_code != 200:
        print(f"Index '{INDEX}' belum ada atau ES belum hidup. Status:", r.status_code)
        sys.exit(1)

    counters = defaultdict(int)
    ndjson_lines = []

    # Buka CSV dengan utf-8-sig agar BOM hilang
    with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        # Normalisasi nama kolom (strip spasi)
        reader.fieldnames = [name.strip() for name in reader.fieldnames]

        # Hitung total baris untuk tqdm progress bar
        total = sum(1 for _ in open(CSV_PATH, encoding="utf-8-sig")) - 1
        f.seek(0)
        reader = csv.DictReader(f)
        reader.fieldnames = [name.strip() for name in reader.fieldnames]

        for row in tqdm(reader, total=total):
            # Ambil nilai wilayah
            Wilayah = row.get("Wilayah") or "NA"
            _id = gen_doc_id(Wilayah, counters)

            # Bersihkan nilai kosong → None
            for k, v in row.items():
                if v == "":
                    row[k] = None

            # Action line
            ndjson_lines.append(
                f'{{"index":{{"_index":"{INDEX}","_id":"{_id}"}}}}\n'
            )
            # Source line
            ndjson_lines.append(json.dumps(row, ensure_ascii=False) + "\n")

    # Kirim bulk ke Elasticsearch
    bulk_sender(ndjson_lines)
    print("✅ Selesai upload data ke Elasticsearch.")

if __name__ == "__main__":
    main()
