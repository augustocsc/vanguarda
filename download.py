import json
import requests
import os
import re
from urllib.parse import urlparse, unquote
import datetime
import zipfile
import pandas as pd

def download_file(url, dest_dir):

    ensure_dir(dest_dir)

    try:
        resp = requests.get(url, stream=True, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"Failed to download {url}: {e}")
        return None

    # Try to get filename from Content-Disposition
    filename = None
    cd = resp.headers.get('content-disposition')
    if cd:
        m = re.search(r"filename\*=(?:[^\']*')?([^;]+)", cd)
        if m:
            filename = unquote(m.group(1).strip().strip('"'))
        else:
            m = re.search(r'filename="?([^";]+)"?', cd)
            if m:
                filename = m.group(1)

    # Fallback to URL path
    if not filename:
        filename = os.path.basename(unquote(urlparse(url).path)) or "downloaded.file"

    # Create a directory for the file
    file_dir = os.path.join(dest_dir, os.path.splitext(filename)[0])
    ensure_dir(file_dir)

    # Update the destination path to save the file in the new directory
    dest_path = os.path.join(file_dir, filename)
    
    try:
        with open(dest_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
    except OSError as e:
        print(f"Failed to write file {dest_path}: {e}")
        return None

    print(f"Downloaded: {dest_path}")
    return dest_path

def ensure_dir(directory):
    if not os.path.exists(directory):
        os.makedirs(directory)

def unzip_file(zip_path, extract_to):
    
    ensure_dir(extract_to)
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_to)
        print(f"Extracted: {zip_path} to {extract_to}")
    except zipfile.BadZipFile as e:
        print(f"Failed to unzip {zip_path}: {e}")

if __name__ == "__main__":

    path_fonte = 'fonte.json'
    anos = [2022]

    ensure_dir('data')
    ensure_dir('data/raw')
    ensure_dir('data/processed')

    # Create timestamped directory
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    raw_dir = os.path.join('data/raw', timestamp)
    ensure_dir(raw_dir)
    #abrir o arquivo com a fonte dos dados
    with open(path_fonte, 'r') as f:
        fonte = json.load(f)

    #iterando sobre os arquivos
    for ano in anos:
        for key, value in fonte.items():

            print(f"Dataset: {value['name']} - Year: {ano}")
            dest_path = download_file(value['url'].replace('{ano}', str(ano)), raw_dir)

            unzip_file(dest_path, raw_dir)

            if value['regiao'] == 'geral':
                # keep only files that contain "_SP" in their filename; remove others
                removed = False
                for fname in os.listdir(raw_dir):
                    fpath = os.path.join(raw_dir, fname)
                    if not os.path.isfile(fpath):
                        continue
                    if "_SP" not in fname:
                        try:
                            os.remove(fpath)
                            print(f"Removed: {fpath}")
                            removed = True
                        except OSError as e:
                            print(f"Failed to remove {fpath}: {e}")
                if not removed:
                    try:
                        df = pd.read_csv(dest_path, encoding='latin1', sep=';')
                        df_sp = df[df['SG_UF'] == 'SP']
                        output_path = dest_path.replace('.csv', '_SP.csv')
                        df_sp.to_csv(output_path, index=False, sep=';')
                        os.remove(dest_path)
                        print(f"Filtered SP data and saved to: {output_path}")
                    except Exception as e:
                        print(f"Failed to process CSV file {dest_path}: {e}")

            # Delete the directory
            try:
                os.rmdir(os.path.dirname(dest_path))
                print(f"Removed directory: {os.path.dirname(dest_path)}")
            except OSError as e:
                print(f"Failed to remove directory {os.path.dirname(dest_path)}: {e}")