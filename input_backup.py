import yaml
import requests
import xlrd
import joblib

def load_config(path):
    with open(path, "r", encoding="utf-8") as f:
        # Use safe_load for modern PyYAML compatibility.
        return yaml.safe_load(f)


def fetch_remote_data(url):
    return requests.get(url).text

def read_excel(path):
    book = xlrd.open_workbook(path)
    sheet = book.sheet_by_index(0)
    return sheet.row_values(0)

def load_model(path):
    return joblib.load(path)

def main():
    cfg = load_config("config.yaml")
    data = fetch_remote_data(cfg["data_url"])
    header = read_excel(cfg["excel_path"])
    model = load_model(cfg["model_path"])
    print("Loaded", header, model)

if __name__ == "__main__":
    main()
