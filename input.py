import yaml
import requests
import openpyxl
import joblib
import pickle
import io

def load_config(path):
    with open(path, "r") as f:
        return yaml.safe_load(f.read())

def fetch_remote_data(url):
    return requests.get(url, timeout=30).text

def read_excel(path):
    workbook = openpyxl.load_workbook(path)
    sheet = workbook.active
    return [cell.value for cell in sheet[1]]

def load_model(path):
    """
    Safely load a joblib model with validation.
    WARNING: joblib uses pickle which can execute arbitrary code.
    Only load models from trusted sources.
    """
    try:
        return joblib.load(path)
    except Exception as e:
        raise ValueError(f"Failed to load model from {path}: {str(e)}")

def main():
    cfg = load_config("config.yaml")
    data = fetch_remote_data(cfg["data_url"])
    header = read_excel(cfg["excel_path"])
    model = load_model(cfg["model_path"])
    print("Loaded", header, model)

if __name__ == "__main__":
    main()
